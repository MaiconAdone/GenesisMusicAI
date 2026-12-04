"""Contraponto de 4a especie (sincopas): o contraponto ataca no tempo fraco e liga a nota ao tempo
forte seguinte. Usa a linha achatada e a busca em feixe de `florid` (per=2) com regras proprias.

Posicoes: j par = tempo forte (nota ligada da posicao anterior), j impar = ataque no tempo fraco.
A posicao 0 (primeiro tempo forte) e um ataque comum (sem pausa inicial) e a final e sempre um
ataque novo.

Regras (ambos os modos):
- ataque no tempo fraco sempre consonante;
- tempo forte ligado e dissonante = retardo: so os tipos classicos (acima: 7-6, 4-3, 9-8; abaixo:
  2-3/9-10), resolvendo por grau conjunto descendente numa consonancia;
- no modo "free" com `chord_pcs`, nota ligada fora do acorde tem o mesmo tratamento de retardo;
- tempo forte sem ligadura (sincopa quebrada) deve ser consonante;
- sem 5as/8as paralelas entre ataques fracos consecutivos nem entre tempos fortes consecutivos.
Modo "strict" acrescenta: no maximo max(1, n//2) sincopas quebradas (custo alto na busca) (a pratica classica quebra a
especie quando a preparacao e impossivel, ex.: abaixo de Fa-Re-Do), inicio perfeito (abaixo: na
tonica), fim em unissono/8a na tonica, sensivel antes do fim, sem nota repetida, sem unissono
interno no tempo forte, espacamento maximo de 19 semitons.
"""

from __future__ import annotations

import random

from engines.counterpoint import florid
from engines.counterpoint.species import (
    ALLOWED_LEAPS,
    CONSONANT,
    PERFECT,
    Violation,
    _leading_tone,
    harmonic_interval,
    held_clash,
    motion,
)
from scientific_core.music_theory.scales import Scale

ENGINE_VERSION = "0.3.0"  # v0.19.0: nota sustentada x ataques da voz dada (held_clash)
PER = 2
SUSPENSIONS_ABOVE = {10, 11, 5, 1, 2}  # 7-6, 4-3, 9-8 (classe do intervalo no tempo forte)
SUSPENSIONS_BELOW = {1, 2}  # 2-3 (e 9-10)
_MOTION_COST = {"contrary": 0.0, "oblique": 0.5, "similar": 1.0, "parallel": 1.2, "static": 2.0}


def _pair(line, cp, j, above):
    return (cp[j], line[j]) if above else (line[j], cp[j])


def cadence_note(line: list[int], scale: Scale) -> int:
    """Classe da nota antes do fim: a sensivel, ou o grau abaixo da tonica quando o cantus chega a
    tonica por semitom descendente (cadencia frigia: Fa-Mi no cantus, Re-Mi no contraponto)."""
    if (line[-3] - line[-1]) % 12 == 1:
        return (scale.tonic + 10) % 12
    return _leading_tone(scale)


def max_broken(total: int) -> int:
    """Sincopas quebradas toleradas no modo estrito para uma linha de `total` posicoes."""
    return max(1, ((total + 1) // 2) // 2)


def is_tied(cp: list[int], j: int, total: int) -> bool:
    """Tempo forte interno que repete a nota do ataque fraco anterior (ligadura)."""
    return j % 2 == 0 and 0 < j < total - 1 and cp[j] == cp[j - 1]


def is_suspension(line, cp, j, above, chord_pcs) -> bool:
    """Nota ligada que exige resolucao (dissonante com a voz dada ou fora do acorde)."""
    if not is_tied(cp, j, len(line)):
        return False
    return florid.needs_resolution(line, cp, j, above, chord_pcs)


def violations_at(line: list[int], cp: list[int], j: int, scale: Scale, above: bool = True,
                  mode: str = "strict", chord_pcs: list[tuple[int, ...]] | None = None,
                  inner: list | None = None) -> list[Violation]:
    total = len(line)
    strong = j % 2 == 0
    m = cp[j]
    hi, lo = _pair(line, cp, j, above)
    iv = harmonic_interval(hi, lo)
    tied = is_tied(cp, j, total)
    v: list[Violation] = []
    if hi < lo:
        v.append(Violation(j, "voice_crossing"))
    if inner is not None and held_clash(m, inner[j], above,
                                        (SUSPENSIONS_ABOVE if above else SUSPENSIONS_BELOW) if tied else ()):
        v.append(Violation(j, "held_dissonance"))
    if mode == "strict" and abs(hi - lo) > 19:
        v.append(Violation(j, "spacing", f"{abs(hi - lo)} st"))
    if strong:
        if tied and iv not in CONSONANT:
            if iv not in (SUSPENSIONS_ABOVE if above else SUSPENSIONS_BELOW):
                v.append(Violation(j, "bad_suspension", f"ic={iv}"))
        elif iv not in CONSONANT:
            v.append(Violation(j, "dissonance", f"ic={iv}"))
        if mode == "strict" and 0 < j < total - 1 and not tied:
            broken = sum(not is_tied(cp, k, total) for k in range(2, j + 1, 2))
            if broken > max_broken(total):
                v.append(Violation(j, "too_many_broken_syncopations", f"{broken}"))
        if mode == "strict" and 0 < j < total - 1 and hi == lo:
            v.append(Violation(j, "internal_unison"))
    else:
        if iv not in CONSONANT:
            v.append(Violation(j, "dissonance", f"ic={iv}"))
        if is_suspension(line, cp, j - 1, above, chord_pcs) and m - cp[j - 1] not in (-1, -2):
            v.append(Violation(j, "suspension_not_resolved"))
    if j > 0 and not tied:
        leap = abs(m - cp[j - 1])
        if leap not in ALLOWED_LEAPS:
            v.append(Violation(j, "forbidden_leap", f"{leap} st"))
        if mode == "strict" and leap == 0:
            v.append(Violation(j, "repeated_note"))
    if j >= 2:  # 5as/8as entre posicoes de mesmo tipo (fortes ou ataques fracos) consecutivas
        hi2, lo2 = _pair(line, cp, j - 2, above)
        if iv in PERFECT and harmonic_interval(hi2, lo2) == iv and \
                motion(hi2, hi, lo2, lo) in ("parallel", "similar"):
            v.append(Violation(j, "parallel_perfect_downbeats" if strong else "parallel_perfect_offbeats",
                               f"ic={iv}"))
    if j > 0:
        phi, plo = _pair(line, cp, j - 1, above)
        if iv in PERFECT and harmonic_interval(phi, plo) == iv and \
                motion(phi, hi, plo, lo) in ("parallel", "similar"):
            v.append(Violation(j, "parallel_perfect", f"ic={iv}"))
    if mode == "strict":
        if j == 0 and (iv not in PERFECT or (not above and m % 12 != scale.tonic)):
            v.append(Violation(0, "start_not_perfect"))
        if j == total - 1 and (iv != 0 or m % 12 != scale.tonic):
            v.append(Violation(j, "end_not_octave_on_tonic"))
        if j == total - 2 and m % 12 != cadence_note(line, scale):
            v.append(Violation(j, "no_clausula_vera", "nota antes do fim deve ser a sensivel"))
    return v


def check(cf: list[int], cp: list[int], scale: Scale, above: bool = True, mode: str = "strict",
          cf_weak: list[int] | None = None,
          chord_pcs: list[tuple[int, ...]] | None = None, inner: list | None = None) -> list[Violation]:
    """Verifica uma 4a especie (len(cp) == 2*len(cf) - 1; nota ligada repetida no tempo forte)."""
    sub = None if cf_weak is None else [[w] for w in cf_weak]
    line = florid.flatten(cf, PER, sub)
    if len(cp) != len(line):
        return [Violation(-1, "length", f"{len(cp)} != {len(line)}")]
    out: list[Violation] = []
    for j in range(len(line)):
        out += violations_at(line, cp, j, scale, above, mode, chord_pcs, inner)
    return out


def _cost(line, cp, j, above, center, chord_pcs) -> float:
    m = cp[j]
    total = len(line)
    c = abs(m - center) / 16
    gap = abs(m - line[j])
    if gap > 19:
        c += (gap - 19) / 2
    if j == 0:
        return c
    if j % 2 == 0:
        if is_tied(cp, j, total):
            return c + (0.0 if is_suspension(line, cp, j, above, chord_pcs) else 0.4)
        c += 3.0 if j < total - 1 else 0.0  # sincopa quebrada
    elif chord_pcs is not None and chord_pcs[j] and m % 12 not in chord_pcs[j]:
        c += 2.0
    d = m - cp[j - 1]
    c += 0.0 if 1 <= abs(d) <= 2 else (2.0 if d == 0 else 0.6 + abs(d) / 4)
    if j >= 2 and j % 2 == 1:
        if m == cp[j - 2]:
            c += 0.8
        hi2, lo2 = _pair(line, cp, j - 2, above)
        hi, lo = _pair(line, cp, j, above)
        c += _MOTION_COST[motion(hi2, hi, lo2, lo)]
        if harmonic_interval(hi, lo) in PERFECT:
            c += 1.0
    return c


def beam_fourth_species(cf: list[int], scale: Scale, rng: random.Random, above: bool = True,
                        mode: str = "strict", low: int | None = None, high: int | None = None,
                        cf_weak: list[int] | None = None,
                        chord_pcs: list[tuple[int, ...]] | None = None, beam: int = 24,
                        avoid_parallels_with: list[list[int | None]] | None = None,
                        prev: tuple[int, int | None] | None = None,
                        inner: list | None = None, held_soft: bool = False) -> list[int] | None:
    sub = None if cf_weak is None else [[w] for w in cf_weak]

    def checker(line, cp, j):
        return violations_at(line, cp, j, scale, above, mode, chord_pcs, inner)

    def coster(line, cp, j, center):
        return _cost(line, cp, j, above, center, chord_pcs)

    return florid.beam_search(cf, scale, rng, PER, above, mode, low, high, sub, chord_pcs, beam,
                              avoid_parallels_with, checker=checker, coster=coster, prev=prev,
                              held_soft=held_soft)


def strict_fourth_species(cf: list[int], scale: Scale, rng: random.Random, above: bool = True,
                          beam: int = 32) -> list[int] | None:
    lo = min(cf) + (3 if above else -16)
    hi = max(cf) + (16 if above else -3)
    for b in (beam, beam * 4):
        cp = beam_fourth_species(cf, scale, rng, above, "strict", lo, hi, beam=b)
        if cp is not None and not check(cf, cp, scale, above, "strict"):
            return cp
    return None


def suspensions(cf: list[int], cp: list[int], above: bool = True, cf_weak: list[int] | None = None,
                chord_pcs: list[tuple[int, ...]] | None = None) -> int:
    """Numero de retardos (notas ligadas que resolvem) no contraponto."""
    sub = None if cf_weak is None else [[w] for w in cf_weak]
    line = florid.flatten(cf, PER, sub)
    return sum(is_suspension(line, cp, j, above, chord_pcs) for j in range(len(cp)))
