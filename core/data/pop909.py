"""Leitor do POP909 (Music X Lab, licença MIT) — ver docs/dataset_registry.md.

Cada canção `POP909/<id>/` tem `<id>.mid` (faixas MELODY, BRIDGE, PIANO), `chord_midi.txt`
(início s, fim s, rótulo Harte simplificado, ex. `Bb:min7/b7`, `N` = sem acorde) e
`key_audio.txt` (início s, fim s, `Gb:maj`/`A:min`). Tempos dos acordes estão no relógio do MIDI;
os da tonalidade, no do áudio (diferença pequena; usada só para atribuir a região tonal).
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path

import mido

DATASET_ID = "POP909"
DATASET_SHA256 = "32CEDCC22585EFF9C090791941A0C4E5E6372DAA2A11F7B04BD038F941AC32C6"
DEFAULT_ROOT = Path(__file__).resolve().parents[2] / "datasets" / "raw" / "pop909" / "POP909"

_LETTER = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}

# Qualidades do POP909 → qualidades de scientific_core (sus4(b7) ≈ 7sus4, tratado como "7").
QUALITY_MAP = {
    "maj": "maj", "min": "min", "dim": "dim", "aug": "aug", "sus2": "sus2", "sus4": "sus4",
    "maj7": "maj7", "min7": "min7", "7": "7", "hdim7": "m7b5", "dim7": "dim7",
    "minmaj7": "minmaj7", "maj6": "maj", "min6": "min", "sus4(b7)": "7",
}


def note_pc(name: str) -> int:
    """'Bb' → 10, 'C#' → 1, 'Fb' → 4."""
    if not name or name[0] not in _LETTER:
        raise ValueError(f"nota inválida: {name!r}")
    pc = _LETTER[name[0]]
    for acc in name[1:]:
        if acc == "#":
            pc += 1
        elif acc == "b":
            pc -= 1
        else:
            raise ValueError(f"nota inválida: {name!r}")
    return pc % 12


@dataclass(frozen=True)
class ChordLabel:
    root: int
    quality: str  # qualidade de scientific_core
    raw: str


def parse_chord(label: str) -> ChordLabel | None:
    """Rótulo POP909 → ChordLabel; `N` → None. Inversão (`/b3`) é descartada."""
    if label == "N":
        return None
    root, _, rest = label.partition(":")
    quality = rest.split("/", 1)[0]
    if quality not in QUALITY_MAP:
        raise ValueError(f"qualidade desconhecida: {label!r}")
    return ChordLabel(note_pc(root), QUALITY_MAP[quality], label)


@dataclass(frozen=True)
class KeySeg:
    start: float
    end: float
    tonic: int
    mode: str  # "maj" | "min"


@dataclass(frozen=True)
class ChordSeg:
    start: float  # segundos (relógio do MIDI)
    end: float
    chord: ChordLabel | None


@dataclass(frozen=True)
class MelNote:
    start: float  # tempos (beats)
    dur: float
    pitch: int
    start_s: float


@dataclass
class Song:
    id: str
    ticks_per_beat: int
    seconds_per_beat: float  # do primeiro andamento
    keys: list[KeySeg]
    chords: list[ChordSeg]
    melody: list[MelNote] = field(default_factory=list)
    downbeats: list[float] = field(default_factory=list)  # tempos (beats) dos tempos fortes
    chord_onsets: list[float] = field(default_factory=list)  # início (beats) de cada troca de acorde

    def key_at(self, t: float) -> KeySeg:
        """Região tonal que contém t (s); fora das regiões, a mais próxima."""
        for k in self.keys:
            if k.start <= t < k.end:
                return k
        return min(self.keys, key=lambda k: min(abs(t - k.start), abs(t - k.end)))


def _read_table(path: Path) -> list[list[str]]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(line.split())
    return rows


def _tempo_map(mid: mido.MidiFile) -> list[tuple[int, float, int]]:
    """[(tick, segundos no tick, tempo µs/beat)] a partir de todos os set_tempo."""
    changes = []
    for tr in mid.tracks:
        t = 0
        for m in tr:
            t += m.time
            if m.type == "set_tempo":
                changes.append((t, m.tempo))
    changes.sort()
    if not changes or changes[0][0] > 0:
        changes.insert(0, (0, 500000))
    out, sec = [], 0.0
    for i, (tick, tempo) in enumerate(changes):
        if i:
            ptick, _, ptempo = out[-1]
            sec += (tick - ptick) / mid.ticks_per_beat * ptempo / 1e6
        out.append((tick, sec, tempo))
    return out


def tick_to_seconds(tick: int, tmap: list[tuple[int, float, int]], tpb: int) -> float:
    base = max((e for e in tmap if e[0] <= tick), key=lambda e: e[0])
    return base[1] + (tick - base[0]) / tpb * base[2] / 1e6


def seconds_to_beats(sec: float, tmap: list[tuple[int, float, int]], tpb: int) -> float:
    """Inversa de tick_to_seconds, em tempos (beats) do MIDI."""
    base = max((e for e in tmap if e[1] <= sec), key=lambda e: e[1], default=tmap[0])
    return base[0] / tpb + (sec - base[1]) * 1e6 / base[2]


def _melody(mid: mido.MidiFile) -> tuple[list[MelNote], float]:
    tmap = _tempo_map(mid)
    spb = tmap[0][2] / 1e6
    track = next(tr for tr in mid.tracks if tr.name == "MELODY")
    tpb = mid.ticks_per_beat
    t, active, notes = 0, {}, []
    for m in track:
        t += m.time
        if m.type == "note_on" and m.velocity > 0:
            active[m.note] = t
        elif m.type in ("note_off", "note_on") and m.note in active:
            s = active.pop(m.note)
            if t > s:
                notes.append(MelNote(s / tpb, (t - s) / tpb, m.note,
                                     tick_to_seconds(s, tmap, tpb)))
    notes.sort(key=lambda n: (n.start, -n.pitch))
    mono = []  # melodia monofônica: em ataques simultâneos fica a nota mais aguda
    for n in notes:
        if mono and abs(mono[-1].start - n.start) < 1e-9:
            continue
        mono.append(n)
    return mono, spb


def load_song(folder: Path) -> Song:
    sid = folder.name
    keys = []
    for row in _read_table(folder / "key_audio.txt"):
        tonic, mode = row[2].split(":")
        keys.append(KeySeg(float(row[0]), float(row[1]), note_pc(tonic), mode))
    if not keys:
        raise ValueError(f"{sid}: sem tonalidade")
    chords = [ChordSeg(float(r[0]), float(r[1]), parse_chord(r[2]))
              for r in _read_table(folder / "chord_midi.txt")]
    mid = mido.MidiFile(folder / f"{sid}.mid")
    melody, spb = _melody(mid)
    tmap, tpb = _tempo_map(mid), mid.ticks_per_beat
    downbeats = [round(seconds_to_beats(float(r[0]), tmap, tpb), 3)
                 for r in _read_table(folder / "beat_midi.txt") if float(r[2]) == 1.0]
    onsets, prev = [], object()
    for c in chords:  # só trocas reais (rótulos consecutivos iguais não contam)
        lab = c.chord.raw if c.chord else "N"
        if lab != prev:
            onsets.append(round(seconds_to_beats(c.start, tmap, tpb), 3))
        prev = lab
    return Song(sid, tpb, spb, keys, chords, melody, downbeats, onsets)


def song_ids(root: Path = DEFAULT_ROOT) -> list[str]:
    if not root.is_dir():
        raise FileNotFoundError(f"POP909 não encontrado em {root} (ver docs/dataset_registry.md)")
    return sorted(p.name for p in root.iterdir() if p.is_dir() and p.name.isdigit())


def split_ids(ids: list[str], seed: int = 0, valid: float = 0.1,
              test: float = 0.1) -> dict[str, list[str]]:
    """Split por canção (sem vazamento entre versões da mesma música), determinístico."""
    shuffled = sorted(ids)
    random.Random(seed).shuffle(shuffled)
    n_test, n_valid = round(len(ids) * test), round(len(ids) * valid)
    return {"test": sorted(shuffled[:n_test]),
            "valid": sorted(shuffled[n_test:n_test + n_valid]),
            "train": sorted(shuffled[n_test + n_valid:])}
