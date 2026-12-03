"""Motor melodico: motivos em graus de escala, variacoes e realizacao sobre a harmonia."""

from __future__ import annotations

import random
from dataclasses import dataclass

from scientific_core.music_theory.chords import Chord
from scientific_core.music_theory.scales import Scale

ENGINE_VERSION = "0.1.0"


@dataclass(frozen=True)
class Motif:
    """Sequencia de (grau relativo, duracao em beats). Grau None = pausa."""
    degrees: tuple[int | None, ...]
    durations: tuple[float, ...]

    @property
    def length(self) -> float:
        return float(sum(self.durations))


RHYTHM_CELLS: tuple[tuple[float, ...], ...] = (
    (1.0, 0.5, 0.5, 2.0),
    (0.5, 0.5, 1.0, 1.0, 1.0),
    (1.5, 0.5, 1.0, 1.0),
    (0.5, 0.5, 0.5, 0.5, 2.0),
    (1.0, 1.0, 0.5, 0.5, 1.0),
    (0.75, 0.25, 1.0, 2.0),
)


def generate_motif(rng: random.Random, beats: float = 4.0,
                   durations: tuple[float, ...] | None = None) -> Motif:
    """Motivo de 1 compasso: celula ritmica + contorno com predominio de graus conjuntos.

    `durations` substitui a celula fixa (ex.: ritmo amostrado do Genesis Rhythm v2)."""
    if durations is not None:
        if abs(sum(durations) - beats) > 1e-9 or any(d <= 0 for d in durations):
            raise ValueError("durations deve somar `beats` com valores positivos")
        durs = tuple(durations)
    else:
        cells = [c for c in RHYTHM_CELLS if abs(sum(c) - beats) < 1e-9]
        durs = rng.choice(cells)
    steps = [0]
    for _ in range(len(durs) - 1):
        step = rng.choices([-2, -1, 1, 2, 3, -3, 4], weights=[2, 5, 5, 2, 1, 1, 1])[0]
        steps.append(steps[-1] + step)
    return Motif(tuple(steps), tuple(durs))


# ------------------------------------------------------------------ variacoes (transformacoes)

def transpose(m: Motif, k: int) -> Motif:
    return Motif(tuple(None if d is None else d + k for d in m.degrees), m.durations)


def inversion(m: Motif) -> Motif:
    first = next(d for d in m.degrees if d is not None)
    return Motif(tuple(None if d is None else 2 * first - d for d in m.degrees), m.durations)


def retrograde(m: Motif) -> Motif:
    return Motif(tuple(reversed(m.degrees)), tuple(reversed(m.durations)))


def augmentation(m: Motif, factor: float = 2.0) -> Motif:
    return Motif(m.degrees, tuple(d * factor for d in m.durations))


def rhythmic_variation(m: Motif, rng: random.Random) -> Motif:
    """Divide uma nota longa em duas (mantem duracao total)."""
    idx = [i for i, d in enumerate(m.durations) if d >= 1.0]
    if not idx:
        return m
    i = rng.choice(idx)
    half = m.durations[i] / 2
    deg = m.degrees[i]
    nxt = None if deg is None else deg + rng.choice([-1, 1])
    return Motif(m.degrees[:i] + (deg, nxt) + m.degrees[i + 1:],
                 m.durations[:i] + (half, half) + m.durations[i + 1:])


VARIATIONS = ("original", "sequence_up", "sequence_down", "inversion", "retrograde", "rhythmic")


def vary(m: Motif, kind: str, rng: random.Random) -> Motif:
    if kind == "original":
        return m
    if kind == "sequence_up":
        return transpose(m, 1)
    if kind == "sequence_down":
        return transpose(m, -1)
    if kind == "inversion":
        return inversion(m)
    if kind == "retrograde":
        return retrograde(m)
    if kind == "rhythmic":
        return rhythmic_variation(m, rng)
    raise ValueError(kind)


# ------------------------------------------------------------------ realizacao

def _nearest_with_pc(target: int, pcs: tuple[int, ...]) -> int:
    best = None
    for off in range(7):
        for cand in (target - off, target + off):
            if cand % 12 in pcs:
                return cand
    return target if best is None else best


def realize(m: Motif, scale: Scale, chord: Chord, start_beat: float, anchor_degree: int,
            octave_base: int, low: int, high: int) -> list[tuple[int, float, float, bool]]:
    """Converte motivo em notas MIDI: (pitch, start, dur, strong).

    Notas em tempos fortes (inteiros pares do compasso) sao atraidas ao tom de acorde mais
    proximo; demais permanecem na escala (notas de passagem/vizinhas). Dissonancia nao e
    tratada como erro: apenas os tempos fortes sao ancorados.
    """
    out = []
    t = start_beat
    for deg, dur in zip(m.degrees, m.durations):
        if deg is not None:
            pitch = scale.degree_to_midi(anchor_degree + deg, octave_base)
            strong = abs((t - start_beat) % 2.0) < 1e-9
            if strong:
                pitch = _nearest_with_pc(pitch, chord.pitch_classes)
            while pitch < low:
                pitch += 12
            while pitch > high:
                pitch -= 12
            out.append((pitch, t, dur, strong))
        t += dur
    return out
