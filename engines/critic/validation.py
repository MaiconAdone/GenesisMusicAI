"""Validação do Crítico contra avaliações humanas: o objetivo prevê a nota de quem ouve?

Correlação de postos de Spearman (empates por posto médio), p-valor por permutação (bilateral) e
IC 95% por bootstrap — tudo com `random.Random(seed)`. Abaixo de `min_n` avaliações o resultado é
marcado como insuficiente: os números são mostrados, mas não devem orientar ajuste de pesos.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence

from engines.critic.score import CriticProfile, score

VALIDATION_VERSION = "0.1.0"


def ranks(xs: Sequence[float]) -> list[float]:
    """Postos 1..n; empates recebem a média dos postos."""
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def pearson(x: Sequence[float], y: Sequence[float]) -> float | None:
    n = len(x)
    if n < 2:
        return None
    mx, my = sum(x) / n, sum(y) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y, strict=True))
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    return None if sx == 0 or sy == 0 else sxy / (sx * sy)


def spearman(x: Sequence[float], y: Sequence[float]) -> float | None:
    return pearson(ranks(x), ranks(y))


def permutation_p(x: Sequence[float], y: Sequence[float], n: int = 5000, seed: int = 0) -> float | None:
    """P(|ρ_perm| ≥ |ρ_obs|) com correção +1 (nunca 0)."""
    obs = spearman(x, y)
    if obs is None:
        return None
    rng = random.Random(seed)
    yy = list(y)
    hits = 0
    for _ in range(n):
        rng.shuffle(yy)
        r = spearman(x, yy)
        hits += r is not None and abs(r) >= abs(obs) - 1e-12
    return (hits + 1) / (n + 1)


def bootstrap_ci(x: Sequence[float], y: Sequence[float], n: int = 2000,
                 seed: int = 0) -> list[float] | None:
    rng = random.Random(seed)
    idx = range(len(x))
    vals = []
    for _ in range(n):
        s = [rng.choice(idx) for _ in idx]
        r = spearman([x[i] for i in s], [y[i] for i in s])
        if r is not None:
            vals.append(r)
    if len(vals) < n // 2:  # amostra degenerada (quase sempre sem variância)
        return None
    vals.sort()
    return [round(vals[int(0.025 * len(vals))], 3), round(vals[int(0.975 * len(vals)) - 1], 3)]


def validate(rated: list[dict], profile: CriticProfile | None = None, target: str = "overall",
             min_n: int = 20, seed: int = 0) -> dict:
    """Correlação entre objetivo/componentes do Crítico (recalculados das métricas gravadas) e a
    nota humana `target`, por avaliação."""
    profile = profile or CriticProfile()
    rows = [r for r in rated if r.get(target) is not None and r.get("metrics")]
    y = [float(r[target]) for r in rows]
    scores = [score(r["metrics"], profile) for r in rows]
    series = {"objective": [s.objective for s in scores]}
    for k in profile.weights:
        series[k] = [s.components[k] for s in scores]
    out = {"version": VALIDATION_VERSION, "profile": profile.name, "target": target, "n": len(rows),
           "compositions": len({r["composition_id"] for r in rows}), "min_n": min_n,
           "status": "ok" if len(rows) >= min_n else "insuficiente", "correlations": {}}
    for name, x in series.items():
        rho = spearman(x, y)
        out["correlations"][name] = {
            "spearman": None if rho is None else round(rho, 3),
            "p_perm": None if rho is None else round(permutation_p(x, y, seed=seed), 4),
            "ci95": bootstrap_ci(x, y, seed=seed) if rho is not None else None}
    return out
