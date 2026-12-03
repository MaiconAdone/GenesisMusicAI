"""Escalas convencionais, modais, simetricas e microtonais."""

from __future__ import annotations

from dataclasses import dataclass

from scientific_core.mathematics.pitch import edo_freq

SCALES: dict[str, tuple[int, ...]] = {
    "major": (0, 2, 4, 5, 7, 9, 11),
    "ionian": (0, 2, 4, 5, 7, 9, 11),
    "dorian": (0, 2, 3, 5, 7, 9, 10),
    "phrygian": (0, 1, 3, 5, 7, 8, 10),
    "lydian": (0, 2, 4, 6, 7, 9, 11),
    "mixolydian": (0, 2, 4, 5, 7, 9, 10),
    "aeolian": (0, 2, 3, 5, 7, 8, 10),
    "minor": (0, 2, 3, 5, 7, 8, 10),
    "locrian": (0, 1, 3, 5, 6, 8, 10),
    "harmonic_minor": (0, 2, 3, 5, 7, 8, 11),
    "melodic_minor": (0, 2, 3, 5, 7, 9, 11),
    "major_pentatonic": (0, 2, 4, 7, 9),
    "minor_pentatonic": (0, 3, 5, 7, 10),
    "blues": (0, 3, 5, 6, 7, 10),
    "whole_tone": (0, 2, 4, 6, 8, 10),
    "octatonic_hw": (0, 1, 3, 4, 6, 7, 9, 10),
    "octatonic_wh": (0, 2, 3, 5, 6, 8, 9, 11),
    "chromatic": tuple(range(12)),
}

GREEK_MODES = ("ionian", "dorian", "phrygian", "lydian", "mixolydian", "aeolian", "locrian")


@dataclass(frozen=True)
class Scale:
    tonic: int  # classe de altura 0..11
    name: str

    @property
    def intervals(self) -> tuple[int, ...]:
        return SCALES[self.name]

    @property
    def pitch_classes(self) -> tuple[int, ...]:
        return tuple((self.tonic + i) % 12 for i in self.intervals)

    def degree_to_midi(self, degree: int, octave_base: int = 60) -> int:
        """Grau (0-based, pode ser negativo ou > tamanho) -> nota MIDI a partir de octave_base."""
        n = len(self.intervals)
        octv, idx = divmod(degree, n)
        return octave_base + self.tonic + self.intervals[idx] + 12 * octv

    def contains(self, midi_note: int) -> bool:
        return midi_note % 12 in self.pitch_classes

    def notes_in_range(self, low: int, high: int) -> list[int]:
        return [m for m in range(low, high + 1) if self.contains(m)]


def mode_of(scale: str, rotation: int) -> tuple[int, ...]:
    """Rotacao de uma escala (gera os modos). mode_of('major', 1) == dorian."""
    iv = SCALES[scale]
    r = rotation % len(iv)
    rot = iv[r:] + tuple(x + 12 for x in iv[:r])
    return tuple(x - rot[0] for x in rot)


def edo_scale(divisions: int, steps: tuple[int, ...], f0: float = 261.6255653005986) -> list[float]:
    """Escala microtonal em N-EDO: lista de frequencias para os passos dados."""
    return [edo_freq(s, divisions, f0) for s in steps]


def best_edo_approximation(ratio: float, divisions: int) -> tuple[int, float]:
    """Passo de N-EDO mais proximo de uma razao justa e erro em cents."""
    import math

    exact = divisions * math.log2(ratio)
    step = round(exact)
    return step, (step - exact) * 1200.0 / divisions
