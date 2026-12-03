"""Inteligencia ritmica: ritmos euclidianos, polirritmia, swing e humanizacao."""

from __future__ import annotations

import math
import random


def euclidean(pulses: int, steps: int, rotation: int = 0) -> list[int]:
    """Ritmo euclidiano E(k, n) por distribuicao maximamente uniforme (Bjorklund equivalente).

    onset no passo i  <=>  floor(i*k/n) != floor((i-1)*k/n), com rotacao para iniciar no passo 0.
    """
    if steps <= 0 or not 0 <= pulses <= steps:
        raise ValueError("requer 0 <= pulses <= steps e steps > 0")
    if pulses == 0:
        return [0] * steps
    pattern = [1 if (i * pulses) % steps < pulses else 0 for i in range(steps)]
    r = rotation % steps
    return pattern[r:] + pattern[:r]


def onsets(pattern: list[int]) -> list[int]:
    return [i for i, v in enumerate(pattern) if v]


def inter_onset_intervals(pattern: list[int]) -> list[int]:
    o = onsets(pattern)
    n = len(pattern)
    return [((o[(i + 1) % len(o)] - o[i]) % n) or n for i in range(len(o))]


def polyrhythm(a: int, b: int) -> tuple[int, list[int], list[int]]:
    """Grade comum (MMC) para a:b. Retorna (passos, padrao_a, padrao_b)."""
    grid = math.lcm(a, b)
    pa = [1 if i % (grid // a) == 0 else 0 for i in range(grid)]
    pb = [1 if i % (grid // b) == 0 else 0 for i in range(grid)]
    return grid, pa, pb


def swing_offset(step: int, amount: float, step_len: float) -> float:
    """Atraso em beats para passos impares (swing). amount 0..1 (0.33 ~ tercina)."""
    return amount * step_len if step % 2 == 1 else 0.0


def humanize(value: float, spread: float, rng: random.Random) -> float:
    return value + rng.gauss(0.0, spread)
