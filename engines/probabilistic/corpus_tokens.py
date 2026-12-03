"""Tokenização de canções anotadas (POP909) para os modelos de Markov.

Harmonia: raiz relativa à tônica da região tonal → grau diatônico 0–6 (maior: 0 2 4 5 7 9 11;
menor natural: 0 2 3 5 7 8 10). Raiz cromática, ausência de acorde (`N`) ou mudança de tonalidade
encerram a sequência (não se cria transição artificial). Acordes consecutivos iguais são fundidos.
Melodia: intervalo em semitons (±12, saturado) e duração quantizada; pausa longa encerra a frase.
"""

from __future__ import annotations

import bisect
import itertools
import math
from dataclasses import dataclass

from core.data.pop909 import QUALITY_MAP, Song

DEGREE_PCS = {"maj": (0, 2, 4, 5, 7, 9, 11), "min": (0, 2, 3, 5, 7, 8, 10)}
DEGREES = list(range(7))
INTERVALS = list(range(-12, 13))
DURATIONS = (0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0)
PHRASE_REST = 2.0  # tempos de pausa que encerram uma frase melódica


def _split_runs(items: list) -> list[list]:
    """Divide em None e funde repetições consecutivas."""
    seqs, cur = [], []
    for x in items:
        if x is None:
            if len(cur) > 1:
                seqs.append(cur)
            cur = []
        elif not cur or cur[-1] != x:
            cur.append(x)
    if len(cur) > 1:
        seqs.append(cur)
    return seqs


def harmony_sequences(song: Song, kind: str = "degree") -> dict[str, list[list]]:
    """{'maj': [...], 'min': [...]} com tokens grau (int) ou 'rich' ('int:qualidade')."""
    if kind not in ("degree", "rich"):
        raise ValueError(kind)
    out: dict[str, list[list]] = {"maj": [], "min": []}
    stream: list[tuple[str, object]] = []  # (modo, token|None)
    prev_key = None
    for seg in song.chords:
        key = song.key_at((seg.start + seg.end) / 2)
        if prev_key is not None and key != prev_key:
            stream.append((prev_key.mode, None))
        prev_key = key
        if seg.chord is None:
            stream.append((key.mode, None))
            continue
        iv = (seg.chord.root - key.tonic) % 12
        if kind == "rich":
            stream.append((key.mode, f"{iv}:{seg.chord.quality}"))
        else:
            pcs = DEGREE_PCS[key.mode]
            stream.append((key.mode, pcs.index(iv) if iv in pcs else None))
    # separa por modo mantendo as quebras
    for mode in out:
        items = [tok if m == mode else None for m, tok in stream]
        out[mode] = _split_runs(items)
    return out


def quantize_duration(d: float) -> float:
    """Duração (tempos) → valor de DURATIONS mais próximo em escala logarítmica."""
    if d <= 0:
        raise ValueError("duração > 0")
    return min(DURATIONS, key=lambda q: abs(math.log2(d / q)))


def phrases(song: Song) -> list[list]:
    """Frases melódicas: pausa > PHRASE_REST tempos encerra a frase."""
    out, notes = [], []
    for n in song.melody:
        if notes and n.start - (notes[-1].start + notes[-1].dur) > PHRASE_REST:
            out.append(notes)
            notes = []
        notes.append(n)
    if notes:
        out.append(notes)
    return out


IOI_VOCAB = list(range(1, 17))  # intervalo entre ataques em semicolcheias (16 = ≥ 1 compasso 4/4)


def ioi_token(beats: float) -> int:
    """Intervalo entre ataques (tempos) → semicolcheias arredondadas, saturado em 1..16."""
    return max(1, min(16, round(beats * 4)))


def rhythm_sequences(song: Song) -> list[list[int]]:
    """Por frase (≥ 3 notas): tokens IOI entre ataques consecutivos."""
    return [[ioi_token(b.start - a.start) for a, b in itertools.pairwise(ph)]
            for ph in phrases(song) if len(ph) >= 3]


BAR_POSITIONS = 16  # semicolcheias num compasso 4/4
CHORD_DIST_MAX = 16  # semicolcheias até a próxima troca de acorde (16 = ≥ 1 compasso ou nenhuma)


def bar_position(beat: float, downbeats: list[float]) -> int:
    """Posição métrica (semicolcheia 0..15) do ataque, a partir do último tempo forte anotado.
    Antes do primeiro tempo forte, extrapola compassos de 4 tempos para trás."""
    i = bisect.bisect_right(downbeats, beat + 1e-6) - 1
    if i >= 0:
        ref = downbeats[i]
    elif downbeats:
        ref = downbeats[0] - 4 * math.ceil((downbeats[0] - beat) / 4)
    else:
        ref = 0.0
    return round((beat - ref) * 4) % BAR_POSITIONS


def chord_distance(beat: float, chord_onsets: list[float]) -> int:
    """Semicolcheias até a próxima troca de acorde estritamente depois do ataque (saturado)."""
    i = bisect.bisect_right(chord_onsets, beat + 1e-6)
    if i >= len(chord_onsets):
        return CHORD_DIST_MAX
    return max(0, min(CHORD_DIST_MAX, round((chord_onsets[i] - beat) * 4)))


@dataclass(frozen=True)
class RhythmPhrase:
    """Alvo iois[i] = IOI da nota i à i+1; condições pos/chord_dist são da nota i (causal)."""
    iois: list[int]
    pos: list[int]
    chord_dist: list[int]


def rhythm_phrases(song: Song) -> list[RhythmPhrase]:
    out = []
    for ph in phrases(song):
        if len(ph) < 3:
            continue
        out.append(RhythmPhrase(
            [ioi_token(b.start - a.start) for a, b in itertools.pairwise(ph)],
            [bar_position(n.start, song.downbeats) for n in ph[:-1]],
            [chord_distance(n.start, song.chord_onsets) for n in ph[:-1]]))
    return out


def melody_sequences(song: Song) -> list[tuple[list[int], list[float]]]:
    """Frases: (intervalos entre notas consecutivas, durações quantizadas de cada nota)."""
    out = []
    for ph in phrases(song):
        if len(ph) < 3:
            continue
        ivs = [max(-12, min(12, b.pitch - a.pitch)) for a, b in itertools.pairwise(ph)]
        out.append((ivs, [quantize_duration(n.dur) for n in ph]))
    return out


RICH_VOCAB = [f"{iv}:{q}" for iv in range(12) for q in sorted(set(QUALITY_MAP.values()))]
