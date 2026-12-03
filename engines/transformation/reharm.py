"""Motor de transformacao: reharmonizacao por operacoes neo-riemannianas P/L/R."""

from __future__ import annotations

import random

from scientific_core.geometry.tonal_geometry import apply_plr
from scientific_core.music_theory.chords import Chord

ENGINE_VERSION = "0.1.0"

_TRIAD = {"maj": "maj", "maj7": "maj", "maj9": "maj", "min": "min", "min7": "min", "min9": "min"}


def to_triad(ch: Chord) -> Chord | None:
    q = _TRIAD.get(ch.quality)
    return Chord(ch.root, q, ch.function) if q else None


def plr_reharmonize(chords: list[Chord], rng: random.Random, prob: float,
                    ops: tuple[str, ...] = ("R", "L", "P")) -> list[Chord]:
    """Substitui triades (ou tetrades maj/min reduzidas) por P, L ou R, preservando o primeiro acorde,
    a cadencia final (2 ultimos) e acordes ja marcados (pivo, dominantes, substituicoes).

    R e L mantem duas notas comuns (substitutos de mesma funcao); P troca o modo (emprestimo modal).
    """
    out = list(chords)
    for i, ch in enumerate(out):
        if i == 0 or i >= len(out) - 2 or ch.tags:
            continue
        tri = to_triad(ch)
        if tri is None or rng.random() >= prob:
            continue
        op = rng.choice(ops)
        new = apply_plr(tri, op)
        out[i] = Chord(new.root, new.quality, function=f"{op}({ch.function})", tags=("plr", f"plr:{op}"))
    return out
