"""Contraponto de 2a especie (duas notas contra uma): verificador de regras e busca em feixe.

O cantus e achatado numa linha de 2n-1 posicoes: tempo forte (pares) e fraco (impares); a ultima
posicao e a nota final (forte). `cf_weak` permite que a voz dada mude no tempo fraco (contramelodia
contra uma melodia real); por padrao ela se mantem (cantus classico).

Regras (ambos os modos):
- tempo forte sempre consonante; sem cruzamento de vozes; saltos de ALLOWED_LEAPS;
- tempo fraco dissonante so como nota de passagem: chegada e saida por grau conjunto, na mesma direcao
  (no modo "free" com `chord_pcs`, nota fora do acorde no tempo fraco recebe o mesmo tratamento);
- sem 5as/8as paralelas entre posicoes consecutivas nem entre tempos fortes consecutivos.
Modo "strict" acrescenta: inicio perfeito (abaixo: na tonica), fim em unissono/8a na tonica, sensivel no
ultimo tempo fraco (clausula vera), sem unissono interno no tempo forte, sem nota repetida, sem 5a/8a
direta no tempo forte com salto na voz superior, espacamento maximo de 19 semitons.
"""

from __future__ import annotations

import random

from engines.counterpoint.species import (
    ALLOWED_LEAPS,
    CONSONANT,
    PERFECT,
    Violation,
    _candidates,
    _leading_tone,
    _parallel_with_others,
    harmonic_interval,
    motion,
)
from scientific_core.music_theory.scales import Scale

ENGINE_VERSION = "0.1.0"
_MOTION_COST = {"contrary": 0.0, "oblique": 0.5, "similar": 1.0, "parallel": 1.2, "static": 2.0}


def flatten(cf: list[int], cf_weak: list[int] | None = None) -> list[int]:
    """[cf0, w0, cf1, w1, ..., cf_{n-1}] com w_i = cf_weak[i] (padrao: cf[i])."""
    n = len(cf)
    if n < 2:
        raise ValueError("cantus com >= 2 notas")
    weak = cf[:-1] if cf_weak is None else cf_weak
    if len(weak) != n - 1:
        raise ValueError(f"cf_weak deve ter {n - 1} notas")
    line: list[int] = []
    for i in range(n - 1):
        line += [cf[i], weak[i]]
    return line + [cf[-1]]


def _pair(line: list[int], cp: list[int], j: int, above: bool) -> tuple[int, int]:
    return (cp[j], line[j]) if above else (line[j], cp[j])


def _needs_passing(line, cp, j, above, chord_pcs) -> bool:
    hi, lo = _pair(line, cp, j, above)
    if harmonic_interval(hi, lo) not in CONSONANT:
        return True
    return chord_pcs is not None and bool(chord_pcs[j]) and cp[j] % 12 not in chord_pcs[j]


def violations_at(line: list[int], cp: list[int], j: int, scale: Scale, above: bool = True,
                  mode: str = "strict", chord_pcs: list[tuple[int, ...]] | None = None) -> list[Violation]:
    """Regras que envolvem a posicao j, dado cp[:j+1] (a linha achatada inteira e conhecida)."""
    total = len(line)
    strong = j % 2 == 0
    m = cp[j]
    hi, lo = _pair(line, cp, j, above)
    iv = harmonic_interval(hi, lo)
    v: list[Violation] = []
    if hi < lo:
        v.append(Violation(j, "voice_crossing"))
    if strong and iv not in CONSONANT:
        v.append(Violation(j, "dissonance", f"ic={iv}"))
    if mode == "strict" and abs(hi - lo) > 19:
        v.append(Violation(j, "spacing", f"{abs(hi - lo)} st"))
    if j > 0:
        prev = cp[j - 1]
        leap = abs(m - prev)
        if leap not in ALLOWED_LEAPS:
            v.append(Violation(j, "forbidden_leap", f"{leap} st"))
        if mode == "strict" and leap == 0:
            v.append(Violation(j, "repeated_note"))
        if not strong and _needs_passing(line, cp, j, above, chord_pcs) and not 1 <= leap <= 2:
            v.append(Violation(j, "dissonance_not_by_step"))
        if strong and _needs_passing(line, cp, j - 1, above, chord_pcs):
            d0, d1 = prev - cp[j - 2], m - prev
            if not (1 <= abs(d1) <= 2 and d0 * d1 > 0):
                v.append(Violation(j - 1, "not_passing_tone"))
        phi, plo = _pair(line, cp, j - 1, above)
        piv = harmonic_interval(phi, plo)
        mv = motion(phi, hi, plo, lo)
        if iv in PERFECT and piv == iv and mv in ("parallel", "similar"):
            v.append(Violation(j, "parallel_perfect", f"ic={iv}"))
        elif mode == "strict" and strong and iv in PERFECT and mv == "similar" and abs(hi - phi) > 2:
            v.append(Violation(j, "direct_perfect"))
    if strong and j >= 2:
        hi2, lo2 = _pair(line, cp, j - 2, above)
        if iv in PERFECT and harmonic_interval(hi2, lo2) == iv and \
                motion(hi2, hi, lo2, lo) in ("parallel", "similar"):
            v.append(Violation(j, "parallel_perfect_downbeats", f"ic={iv}"))
    if mode == "strict":
        if j == 0 and (iv not in PERFECT or (not above and m % 12 != scale.tonic)):
            v.append(Violation(0, "start_not_perfect"))
        if j == total - 1 and (iv != 0 or m % 12 != scale.tonic):
            v.append(Violation(j, "end_not_octave_on_tonic"))
        if j == total - 2 and m % 12 != _leading_tone(scale):
            v.append(Violation(j, "no_clausula_vera", "ultimo tempo fraco deve ser a sensivel"))
        if strong and 0 < j < total - 1 and hi == lo:
            v.append(Violation(j, "internal_unison"))
    return v


def check_second_species(cf: list[int], cp: list[int], scale: Scale, above: bool = True,
                         mode: str = "strict", cf_weak: list[int] | None = None,
                         chord_pcs: list[tuple[int, ...]] | None = None) -> list[Violation]:
    """Verifica um contraponto de 2a especie (len(cp) == 2*len(cf) - 1). Vazio = valido."""
    line = flatten(cf, cf_weak)
    if len(cp) != len(line):
        return [Violation(-1, "length", f"{len(cp)} != {len(line)}")]
    out: list[Violation] = []
    for j in range(len(line)):
        out += violations_at(line, cp, j, scale, above, mode, chord_pcs)
    return out


def _cost(line, cp, j, above, center, chord_pcs) -> float:
    m = cp[j]
    strong = j % 2 == 0
    c = abs(m - center) / 16
    gap = abs(m - line[j])
    if gap > 19:
        c += (gap - 19) / 2
    if chord_pcs is not None and chord_pcs[j] and m % 12 not in chord_pcs[j]:
        c += 3.0 if strong else 0.5
    if j == 0:
        return c
    d = m - cp[j - 1]
    c += 0.0 if 1 <= abs(d) <= 2 else (2.0 if d == 0 else 0.6 + abs(d) / 4)
    if j >= 2:
        if m == cp[j - 2]:
            c += 0.8  # oscilacao/bordadura repetitiva
        pd = cp[j - 1] - cp[j - 2]
        if abs(pd) > 4 and not (abs(d) <= 2 and d * pd < 0):
            c += 2.0  # salto nao compensado
        if strong:
            hi2, lo2 = _pair(line, cp, j - 2, above)
            hi, lo = _pair(line, cp, j, above)
            c += _MOTION_COST[motion(hi2, hi, lo2, lo)]
            if harmonic_interval(hi, lo) in PERFECT and j < len(line) - 1:
                c += 1.5
    return c


def beam_second_species(cf: list[int], scale: Scale, rng: random.Random, above: bool = True,
                        mode: str = "strict", low: int | None = None, high: int | None = None,
                        cf_weak: list[int] | None = None,
                        chord_pcs: list[tuple[int, ...]] | None = None, beam: int = 24,
                        avoid_parallels_with: list[list[int | None]] | None = None) -> list[int] | None:
    """Busca em feixe nota a nota sobre a linha achatada (2n-1 posicoes); desempate por seed.

    `chord_pcs` e `avoid_parallels_with` sao indexados pela linha achatada (2n-1)."""
    line = flatten(cf, cf_weak)
    total = len(line)
    if chord_pcs is not None and len(chord_pcs) != total:
        raise ValueError(f"chord_pcs deve ter {total} entradas")
    if low is None or high is None:
        c = (min(line) + max(line)) // 2 + (9 if above else -9)
        low, high = c - 10, c + 10
    center = (low + high) / 2
    lt = _leading_tone(scale)
    states: list[tuple[float, list[int]]] = [(0.0, [])]
    for j in range(total):
        extra: tuple[int, ...] = ()
        if mode == "strict" and j == total - 2:
            extra = (lt,)
        elif mode == "strict" and j == total - 3:
            # 6o grau elevado (menor melodica ascendente): permite a cadencia 5a-6a -> 8a em
            # modos menores, onde a 5a sobre o 2o grau nao existe na escala (ex.: Si-Fa# em La menor)
            extra = ((scale.tonic + 9) % 12,)
        cands = _candidates(scale, low, high, extra)
        if chord_pcs is not None:
            cands = sorted(set(cands) | {m for m in range(low, high + 1) if m % 12 in chord_pcs[j]})
        nxt: list[tuple[float, float, list[int]]] = []
        for cost, seq in states:
            for m in cands:
                trial = seq + [m]
                if violations_at(line, trial, j, scale, above, mode, chord_pcs):
                    continue
                if j and avoid_parallels_with and _parallel_with_others(trial, j, avoid_parallels_with):
                    continue
                nxt.append((cost + _cost(line, trial, j, above, center, chord_pcs), rng.random(), trial))
        if not nxt:
            return None
        nxt.sort(key=lambda x: (x[0], x[1]))
        seen: set[tuple[int, ...]] = set()
        states = []
        for c, _, s in nxt:
            sig = tuple(s[-2:])
            if sig in seen:
                continue
            seen.add(sig)
            states.append((c, s))
            if len(states) == beam:
                break
    return states[0][1]


def strict_second_species(cf: list[int], scale: Scale, rng: random.Random, above: bool = True,
                          beam: int = 32) -> list[int] | None:
    """2a especie estrita sobre um cantus classico; confirma com o verificador completo."""
    lo = min(cf) + (3 if above else -16)
    hi = max(cf) + (16 if above else -3)
    for b in (beam, beam * 4):
        cp = beam_second_species(cf, scale, rng, above, "strict", lo, hi, beam=b)
        if cp is not None and not check_second_species(cf, cp, scale, above, "strict"):
            return cp
    return None
