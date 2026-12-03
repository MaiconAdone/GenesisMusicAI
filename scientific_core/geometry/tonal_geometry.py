"""Geometria musical: circulo cromatico, ciclo de quintas, Tonnetz, P/L/R e conducao de vozes."""

from __future__ import annotations

import itertools
import math

from scientific_core.music_theory.chords import Chord


def chromatic_circle_xy(p: int, radius: float = 1.0) -> tuple[float, float]:
    """Posicao no circulo cromatico (C no topo, sentido horario)."""
    a = math.pi / 2 - 2 * math.pi * (p % 12) / 12
    return radius * math.cos(a), radius * math.sin(a)


def circle_of_fifths_index(p: int) -> int:
    """Posicao de p no ciclo de quintas (C=0, G=1, D=2, ...). 7 e inverso de 7 mod 12."""
    return (7 * p) % 12


def fifths_distance(a: int, b: int) -> int:
    d = (circle_of_fifths_index(b) - circle_of_fifths_index(a)) % 12
    return min(d, 12 - d)


def tonnetz_coords(p: int) -> tuple[int, int]:
    """Coordenadas inteiras (quintas, tercas maiores) minimas com 7x + 4y = p (mod 12)."""
    best: tuple[int, int] | None = None
    for x in range(-3, 4):
        for y in range(-1, 2):
            if (7 * x + 4 * y) % 12 == p % 12 and (best is None or abs(x) + abs(y) < abs(best[0]) + abs(best[1])):
                best = (x, y)
    assert best is not None
    return best


def _triad(ch: Chord) -> Chord:
    if ch.quality not in ("maj", "min"):
        raise ValueError("P/L/R definidos para triades maiores e menores")
    return ch


def P(ch: Chord) -> Chord:
    """Paralela: C <-> Cm."""
    _triad(ch)
    return Chord(ch.root, "min" if ch.quality == "maj" else "maj")


def L(ch: Chord) -> Chord:
    """Leading-tone: C -> Em ; Em -> C."""
    _triad(ch)
    if ch.quality == "maj":
        return Chord((ch.root + 4) % 12, "min")
    return Chord((ch.root + 8) % 12, "maj")


def R(ch: Chord) -> Chord:
    """Relativa: C -> Am ; Am -> C."""
    _triad(ch)
    if ch.quality == "maj":
        return Chord((ch.root + 9) % 12, "min")
    return Chord((ch.root + 3) % 12, "maj")


def apply_plr(ch: Chord, ops: str) -> Chord:
    table = {"P": P, "L": L, "R": R}
    for o in ops:
        ch = table[o](ch)
    return ch


def voice_leading_distance(a: list[int], b: list[int]) -> int:
    """Menor soma de deslocamentos (mod 12) entre conjuntos de mesmo tamanho (norma L1)."""
    if len(a) != len(b):
        raise ValueError("conjuntos de tamanhos diferentes")
    best = None
    for perm in itertools.permutations(b):
        d = 0
        for x, y in zip(a, perm):
            diff = (y - x) % 12
            d += min(diff, 12 - diff)
        best = d if best is None else min(best, d)
    return int(best or 0)


def nearest_voicing(prev: list[int], target_pcs: tuple[int, ...], low: int = 40, high: int = 76) -> list[int]:
    """Escolhe, para cada voz anterior, a nota mais proxima do novo acorde (conducao parcimoniosa)."""
    result: list[int] = []
    pcs = list(target_pcs)
    best_cost = None
    for perm in itertools.permutations(pcs, len(prev)) if len(pcs) >= len(prev) else []:
        cand = []
        cost = 0
        for v, p in zip(prev, perm):
            options = [m for m in range(low, high + 1) if m % 12 == p]
            m = min(options, key=lambda o: abs(o - v))
            cand.append(m)
            cost += abs(m - v)
        if best_cost is None or cost < best_cost:
            best_cost, result = cost, cand
    if not result:  # mais vozes que notas: dobra classes
        result = [min((m for m in range(low, high + 1) if m % 12 == pcs[i % len(pcs)]),
                      key=lambda o: abs(o - v)) for i, v in enumerate(prev)]
    return sorted(result)
