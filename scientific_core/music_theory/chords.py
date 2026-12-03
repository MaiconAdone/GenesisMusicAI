"""Acordes, campos harmonicos e funcoes."""

from __future__ import annotations

from dataclasses import dataclass, field

from scientific_core.mathematics.pitch import NOTE_NAMES
from scientific_core.music_theory.scales import Scale

CHORD_QUALITIES: dict[str, tuple[int, ...]] = {
    "maj": (0, 4, 7),
    "min": (0, 3, 7),
    "dim": (0, 3, 6),
    "aug": (0, 4, 8),
    "sus2": (0, 2, 7),
    "sus4": (0, 5, 7),
    "maj7": (0, 4, 7, 11),
    "7": (0, 4, 7, 10),
    "min7": (0, 3, 7, 10),
    "m7b5": (0, 3, 6, 10),
    "dim7": (0, 3, 6, 9),
    "minmaj7": (0, 3, 7, 11),
    "aug7": (0, 4, 8, 10),
    "augmaj7": (0, 4, 8, 11),
    "9": (0, 4, 7, 10, 14),
    "maj9": (0, 4, 7, 11, 14),
    "min9": (0, 3, 7, 10, 14),
    "7b9": (0, 4, 7, 10, 13),
    "7#9": (0, 4, 7, 10, 15),
}

_SUFFIX = {"maj": "", "min": "m", "7": "7", "maj7": "maj7", "min7": "m7", "dim": "dim",
           "aug": "+", "m7b5": "m7b5", "dim7": "dim7"}


@dataclass(frozen=True)
class Chord:
    root: int  # classe de altura
    quality: str
    function: str = ""  # ex.: "I", "V7/ii", "subV7/V"
    tags: tuple[str, ...] = field(default=())

    @property
    def intervals(self) -> tuple[int, ...]:
        return CHORD_QUALITIES[self.quality]

    @property
    def pitch_classes(self) -> tuple[int, ...]:
        return tuple((self.root + i) % 12 for i in self.intervals)

    @property
    def symbol(self) -> str:
        return NOTE_NAMES[self.root] + _SUFFIX.get(self.quality, self.quality)

    def voicing(self, base: int = 48, inversion: int = 0) -> list[int]:
        """Notas MIDI em posicao fechada a partir de base, com inversao."""
        root_midi = base + ((self.root - base) % 12)
        notes = [root_midi + i for i in self.intervals]
        for _ in range(inversion % len(notes)):
            notes = notes[1:] + [notes[0] + 12]
        return notes


def identify_quality(intervals: tuple[int, ...]) -> str | None:
    for q, iv in CHORD_QUALITIES.items():
        if tuple(sorted(i % 12 for i in iv)) == tuple(sorted(i % 12 for i in intervals)):
            return q
    return None


def identify_chord(pcs: list[int]) -> Chord | None:
    """Identifica raiz e qualidade testando cada nota como raiz."""
    s = sorted({p % 12 for p in pcs})
    for root in s:
        q = identify_quality(tuple(sorted((p - root) % 12 for p in s)))
        if q:
            return Chord(root, q)
    return None


ROMAN = ("I", "II", "III", "IV", "V", "VI", "VII")


def diatonic_chord(scale: Scale, degree: int, sevenths: bool = False) -> Chord:
    """Empilhamento de tercas sobre o grau (0-based) de uma escala heptatonica."""
    pcs = scale.pitch_classes
    if len(pcs) != 7:
        raise ValueError("campo harmonico por tercas requer escala de 7 notas")
    n = 4 if sevenths else 3
    stack = [pcs[(degree + 2 * k) % 7] for k in range(n)]
    root = stack[0]
    iv = tuple(sorted((p - root) % 12 for p in stack))
    q = identify_quality(iv)
    if q is None:
        raise ValueError(f"qualidade nao reconhecida: {iv}")
    roman = ROMAN[degree % 7]
    if q in ("min", "min7", "dim", "m7b5", "dim7"):
        roman = roman.lower()
    return Chord(root, q, function=roman)


def harmonic_field(scale: Scale, sevenths: bool = False) -> list[Chord]:
    return [diatonic_chord(scale, d, sevenths) for d in range(7)]


def secondary_dominant(target: Chord) -> Chord:
    """V7 do acorde alvo: raiz uma quinta justa acima do alvo."""
    return Chord((target.root + 7) % 12, "7", function=f"V7/{target.function or '?'}",
                 tags=("secondary_dominant",))


def tritone_substitute(dominant: Chord) -> Chord:
    """SubV7: dominante com raiz a um tritono; compartilha o tritono 3-7."""
    if dominant.quality not in ("7", "9", "7b9", "7#9"):
        raise ValueError("substituicao de tritono aplica-se a acordes dominantes")
    return Chord((dominant.root + 6) % 12, "7", function=f"sub{dominant.function or 'V7'}",
                 tags=("tritone_sub",))


def guide_tones(ch: Chord) -> tuple[int, int] | None:
    """Terca e setima (classes de altura) - base do trítono do dominante."""
    iv = ch.intervals
    if len(iv) < 4:
        return None
    return ((ch.root + iv[1]) % 12, (ch.root + iv[3]) % 12)
