"""Motor de navegacao tonal: distancia entre tonalidades, acordes-pivo e planos de modulacao."""

from __future__ import annotations

from dataclasses import dataclass

from scientific_core.geometry.tonal_geometry import fifths_distance
from scientific_core.mathematics.pitch import NOTE_NAMES
from scientific_core.music_theory.chords import Chord, harmonic_field
from scientific_core.music_theory.scales import Scale

ENGINE_VERSION = "0.1.0"

# graus (0-based) preferidos para o pivo na NOVA tonalidade: pre-dominantes primeiro (ii, IV), depois vi, iii
_PIVOT_PREF = (1, 3, 5, 2, 0)


def key_name(s: Scale) -> str:
    return f"{NOTE_NAMES[s.tonic]} {s.name}"


def key_signature_pcs(s: Scale) -> frozenset[int]:
    return frozenset(s.pitch_classes)


def key_distance(a: Scale, b: Scale) -> dict:
    """Distancia entre tonalidades: notas em comum e distancia no ciclo de quintas das relativas maiores."""
    def rel_major(s: Scale) -> int:
        offsets = {"major": 0, "ionian": 0, "minor": 3, "aeolian": 3, "dorian": 10, "phrygian": 8,
                   "lydian": 7, "mixolydian": 5, "locrian": 1, "harmonic_minor": 3, "melodic_minor": 3}
        return (s.tonic + offsets.get(s.name, 0)) % 12

    common = len(key_signature_pcs(a) & key_signature_pcs(b))
    return {"common_tones": common, "fifths": fifths_distance(rel_major(a), rel_major(b))}


@dataclass(frozen=True)
class Pivot:
    chord: Chord
    function_old: str
    function_new: str


def pivot_chords(old: Scale, new: Scale) -> list[Pivot]:
    """Triades diatonicas comuns as duas tonalidades, ordenadas pela funcao na nova (ii, IV, vi, iii, I)."""
    f_old = {(c.root, c.quality): c.function for c in harmonic_field(old)}
    f_new = {(c.root, c.quality): (d, c.function) for d, c in enumerate(harmonic_field(new))}
    pivots = []
    for key, (deg, fn_new) in f_new.items():
        if key in f_old and key[1] in ("maj", "min"):
            pivots.append((_PIVOT_PREF.index(deg) if deg in _PIVOT_PREF else 99, Pivot(
                Chord(key[0], key[1], function=f"{f_old[key]}={fn_new}", tags=("pivot",)),
                f_old[key], fn_new)))
    return [p for _, p in sorted(pivots, key=lambda x: x[0])]


def dominant_of(s: Scale) -> Chord:
    return Chord((s.tonic + 7) % 12, "7", function="V7", tags=("modulation_dominant",))


def plan_modulation(old: Scale, new: Scale) -> tuple[list[Chord], str]:
    """Plano de transicao: [pivo, V7 da nova] (modulacao diatonica por pivo) ou [V7 da nova]
    (modulacao direta/cromatica quando nao ha pivo). O acorde seguinte deve ser a nova tonica."""
    pivots = pivot_chords(old, new)
    if pivots:
        return [pivots[0].chord, dominant_of(new)], "pivot"
    return [dominant_of(new)], "direct"
