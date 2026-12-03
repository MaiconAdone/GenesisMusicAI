"""Exportacao: GMR -> MIDI (mido), WAV (sintese aditiva/ruido em NumPy) e JSON."""

from __future__ import annotations

import json
from pathlib import Path

import mido
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

from core.gmr.schema import GMR, Note, Track
from scientific_core.acoustics.signals import adsr
from scientific_core.mathematics.pitch import midi_to_freq

TPB = 480

# timbres aditivos: amplitudes relativas das parciais 1..n e envelope (a, d, s, r)
TIMBRES: dict[str, tuple[list[float], tuple[float, float, float, float]]] = {
    "bell_piano": ([1.0, 0.45, 0.25, 0.12, 0.08, 0.04], (0.005, 0.35, 0.35, 0.15)),
    "strings": ([1.0, 0.6, 0.45, 0.3, 0.22, 0.15, 0.1, 0.07], (0.12, 0.2, 0.85, 0.25)),
    "bass": ([1.0, 0.5, 0.2, 0.08], (0.005, 0.15, 0.6, 0.06)),
    "additive": ([1.0, 0.5, 0.33, 0.25], (0.01, 0.1, 0.7, 0.1)),
}


# ------------------------------------------------------------------ MIDI

def to_midi(g: GMR, path: str | Path) -> Path:
    mf = mido.MidiFile(ticks_per_beat=TPB, type=1)
    meta = mido.MidiTrack()
    meta.append(mido.MetaMessage("track_name", name=g.title, time=0))
    meta.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(g.bpm), time=0))
    num, den = g.time_signature
    meta.append(mido.MetaMessage("time_signature", numerator=num, denominator=den, time=0))
    meta.append(mido.MetaMessage("end_of_track", time=0))
    mf.tracks.append(meta)
    for t in g.tracks:
        mt = mido.MidiTrack()
        mt.append(mido.MetaMessage("track_name", name=t.name, time=0))
        if not t.is_drum:
            mt.append(mido.Message("program_change", program=t.program, channel=t.channel, time=0))
        events = []
        for n in t.notes:
            on = round(n.start * TPB)
            off = max(on + 1, round((n.start + n.duration) * TPB))
            p = round(n.pitch)
            events.append((off, 0, p, 0))  # note_off antes de note_on no mesmo tick
            events.append((on, 1, p, n.velocity))
        events.sort()
        last = 0
        for tick, kind, p, v in events:
            msg = "note_on" if kind else "note_off"
            mt.append(mido.Message(msg, note=p, velocity=v, channel=t.channel, time=tick - last))
            last = tick
        mt.append(mido.MetaMessage("end_of_track", time=0))
        mf.tracks.append(mt)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    mf.save(path)
    return path


def read_midi_notes(path: str | Path) -> list[tuple[int, int, float, float]]:
    """Le MIDI -> lista (canal, pitch, inicio_beats, duracao_beats). Usado para validar roundtrip."""
    mf = mido.MidiFile(path)
    notes = []
    for tr in mf.tracks:
        tick = 0
        active: dict[tuple[int, int], list[int]] = {}
        for msg in tr:
            tick += msg.time
            if msg.type == "note_on" and msg.velocity > 0:
                active.setdefault((msg.channel, msg.note), []).append(tick)
            elif msg.type in ("note_off", "note_on"):
                st = active.get((msg.channel, msg.note))
                if st:
                    s = st.pop(0)
                    notes.append((msg.channel, msg.note, s / mf.ticks_per_beat, (tick - s) / mf.ticks_per_beat))
    return notes


# ------------------------------------------------------------------ WAV

def _tone(n: Note, timbre: str, sr: int, spb: float, a4: float) -> np.ndarray:
    partials, (a, d, s, r) = TIMBRES.get(timbre, TIMBRES["additive"])
    dur = n.duration * spb + r
    length = int(dur * sr)
    t = np.arange(length) / sr
    f0 = midi_to_freq(n.pitch, a4)
    sig = np.zeros(length)
    for k, amp in enumerate(partials, start=1):
        fk = f0 * k
        if fk >= sr / 2:
            break
        decay = np.exp(-t * (0.6 * k)) if timbre == "bell_piano" else 1.0
        sig += amp * decay * np.sin(2 * np.pi * fk * t)
    env = adsr(length, sr, a, d, s, r)
    return sig * env * (n.velocity / 127.0) / sum(partials)


def _drum(n: Note, sr: int, rng: np.random.Generator) -> np.ndarray:
    p = int(n.pitch)
    if p == 36:  # kick: senoide com queda exponencial de frequencia
        L = int(0.35 * sr)
        t = np.arange(L) / sr
        f = 45 + 110 * np.exp(-t * 30)
        sig = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 9)
    elif p == 38:  # snare: ruido passa-banda + corpo tonal
        L = int(0.25 * sr)
        t = np.arange(L) / sr
        noise = sosfilt(butter(2, [1200, 6000], "bandpass", fs=sr, output="sos"), rng.standard_normal(L))
        sig = 0.7 * noise * np.exp(-t * 20) + 0.4 * np.sin(2 * np.pi * 190 * t) * np.exp(-t * 25)
    elif p == 37:  # rim
        L = int(0.08 * sr)
        t = np.arange(L) / sr
        sig = np.sin(2 * np.pi * 1700 * t) * np.exp(-t * 60)
    else:  # hat: ruido passa-alta curto
        L = int(0.06 * sr)
        t = np.arange(L) / sr
        sig = sosfilt(butter(4, 7000, "highpass", fs=sr, output="sos"), rng.standard_normal(L)) * np.exp(-t * 70)
    return sig * (n.velocity / 127.0)


def render_track(t: Track, total_s: float, sr: int, bpm: float, a4: float, seed: int) -> np.ndarray:
    spb = 60.0 / bpm
    buf = np.zeros(int((total_s + 2.0) * sr))
    rng = np.random.default_rng(seed)
    for n in t.notes:
        x = _drum(n, sr, rng) if t.is_drum else _tone(n, t.timbre, sr, spb, a4)
        i = int(n.start * spb * sr)
        end = min(len(buf), i + len(x))
        buf[i:end] += x[: end - i]
    return buf * t.gain


def to_wav(g: GMR, path: str | Path, sr: int = 44100, peak_dbfs: float = -1.0) -> dict:
    """Renderiza e mixa; normaliza pico para peak_dbfs. Retorna metricas do audio."""
    total_s = g.total_beats * 60.0 / g.bpm
    mix = sum(render_track(t, total_s, sr, g.bpm, g.tuning.a4, g.seed + i) for i, t in enumerate(g.tracks))
    mix = np.asarray(mix)
    peak = float(np.max(np.abs(mix))) or 1.0
    target = 10 ** (peak_dbfs / 20)
    mix = mix / peak * target
    stereo = np.stack([mix, mix], axis=1)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(path, sr, (stereo * 32767).astype(np.int16))
    rms = float(np.sqrt(np.mean(mix ** 2)))
    return {"duration_s": round(len(mix) / sr, 3), "sample_rate": sr, "peak_dbfs": round(peak_dbfs, 2),
            "rms_dbfs": round(20 * np.log10(rms + 1e-12), 2)}


def to_json(g: GMR, path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(g.model_dump(mode="json"), indent=1, ensure_ascii=False), encoding="utf-8")
    return path
