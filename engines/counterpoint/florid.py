"""Contraponto de especies medidas: `per` notas do contraponto contra cada nota do cantus
(2a especie: per=2; 3a especie: per=4). Verificador de regras e busca em feixe por seed.

O cantus e achatado numa linha de per*(n-1)+1 posicoes; a posicao j tem tempo `j % per`
(0 = forte). `sub[i]` (per-1 notas) permite que a voz dada mude dentro da nota do cantus
(contramelodia contra uma melodia real); por padrao ela se mantem (cantus classico).

Regras (ambos os modos):
- tempo forte sempre consonante; sem cruzamento; saltos de ALLOWED_LEAPS;
- tempo fraco dissonante (ou, no modo "free" com `chord_pcs`, fora do acorde) chega por grau
  conjunto e sai como nota de passagem (grau conjunto, mesma direcao); com per=4 tambem como
  bordadura (grau conjunto de volta a nota anterior) ou cambiata (2o tempo, chegada descendente,
  salto de 3a para baixo e grau conjunto ascendente);
- sem 5as/8as paralelas entre posicoes consecutivas nem entre tempos fortes consecutivos.
Modo "strict" acrescenta: inicio perfeito (abaixo: na tonica), fim em unissono/8a na tonica,
sensivel imediatamente antes do fim, sem unissono interno no tempo forte, sem nota repetida,
sem 5a/8a direta no tempo forte com salto na voz superior, espacamento maximo de 19 semitons.
"""

from __future__ import annotations

import random

from engines.counterpoint.species import (
    ALLOWED_LEAPS,
    CONSONANT,
    HELD_COST,
    PERFECT,
    Violation,
    _candidates,
    _leading_tone,
    _parallel_with_others,
    continues_from,
    harmonic_interval,
    held_clash,
    motion,
)
from scientific_core.music_theory.scales import Scale

ENGINE_VERSION = "0.3.0"  # v0.19.0: nota sustentada x ataques da voz dada (held_clash)
_MOTION_COST = {"contrary": 0.0, "oblique": 0.5, "similar": 1.0, "parallel": 1.2, "static": 2.0}


def flatten(cf: list[int], per: int, sub: list[list[int]] | None = None) -> list[int]:
    """[cf0, s0..., cf1, s1..., cf_{n-1}] com per-1 notas `sub[i]` apos cada cf[i] (padrao: cf[i])."""
    n = len(cf)
    if n < 2:
        raise ValueError("cantus com >= 2 notas")
    if per < 2:
        raise ValueError("per >= 2")
    if sub is None:
        sub = [[c] * (per - 1) for c in cf[:-1]]
    if len(sub) != n - 1 or any(len(s) != per - 1 for s in sub):
        raise ValueError(f"sub deve ter {n - 1} grupos de {per - 1} notas")
    line: list[int] = []
    for i in range(n - 1):
        line += [cf[i], *sub[i]]
    return line + [cf[-1]]


def _pair(line: list[int], cp: list[int], j: int, above: bool) -> tuple[int, int]:
    return (cp[j], line[j]) if above else (line[j], cp[j])


def needs_resolution(line, cp, j, above, chord_pcs) -> bool:
    """Nota de tempo fraco que exige tratamento melodico (dissonante ou fora do acorde)."""
    hi, lo = _pair(line, cp, j, above)
    if harmonic_interval(hi, lo) not in CONSONANT:
        return True
    return chord_pcs is not None and bool(chord_pcs[j]) and cp[j] % 12 not in chord_pcs[j]


def _is_step(d: int) -> bool:
    return 1 <= abs(d) <= 2


def _is_cambiata_leap(line, cp, k, per, above, chord_pcs) -> bool:
    """k = posicao da dissonancia; verdadeiro se k sai por 3a descendente no padrao da cambiata."""
    return (per >= 4 and k % per == 1 and k + 1 < len(cp) and cp[k] - cp[k - 1] < 0
            and cp[k + 1] - cp[k] in (-3, -4) and needs_resolution(line, cp, k, above, chord_pcs))


def violations_at(line: list[int], cp: list[int], j: int, scale: Scale, per: int, above: bool = True,
                  mode: str = "strict", chord_pcs: list[tuple[int, ...]] | None = None,
                  inner: list | None = None) -> list[Violation]:
    """Regras que envolvem a posicao j, dado cp[:j+1] (a linha achatada inteira e conhecida).
    `inner[j]`: ataques da voz dada enquanto cp[j] soa."""
    total = len(line)
    strong = j % per == 0
    m = cp[j]
    hi, lo = _pair(line, cp, j, above)
    iv = harmonic_interval(hi, lo)
    v: list[Violation] = []
    if hi < lo:
        v.append(Violation(j, "voice_crossing"))
    if inner is not None and held_clash(m, inner[j], above):
        v.append(Violation(j, "held_dissonance"))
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
        if not strong and needs_resolution(line, cp, j, above, chord_pcs) and not _is_step(m - prev):
            v.append(Violation(j, "dissonance_not_by_step"))
        k = j - 1  # saida da nota anterior, se ela exigia tratamento
        if k % per and needs_resolution(line, cp, k, above, chord_pcs):
            d0, d1 = cp[k] - cp[k - 1], m - cp[k]
            passing = _is_step(d1) and d0 * d1 > 0
            neighbor = per >= 4 and _is_step(d1) and d0 * d1 < 0 and m == cp[k - 1]
            if not (passing or neighbor or _is_cambiata_leap(line, cp, k, per, above, chord_pcs)):
                v.append(Violation(k, "not_passing_tone"))
        if j >= 2 and _is_cambiata_leap(line, cp, j - 2, per, above, chord_pcs) and \
                not 1 <= m - prev <= 2:
            v.append(Violation(j, "cambiata_not_resolved"))
        phi, plo = _pair(line, cp, j - 1, above)
        piv = harmonic_interval(phi, plo)
        mv = motion(phi, hi, plo, lo)
        if iv in PERFECT and piv == iv and mv in ("parallel", "similar"):
            v.append(Violation(j, "parallel_perfect", f"ic={iv}"))
        elif mode == "strict" and strong and iv in PERFECT and mv == "similar" and abs(hi - phi) > 2:
            v.append(Violation(j, "direct_perfect"))
    if strong and j >= per:
        hi2, lo2 = _pair(line, cp, j - per, above)
        if iv in PERFECT and harmonic_interval(hi2, lo2) == iv and \
                motion(hi2, hi, lo2, lo) in ("parallel", "similar"):
            v.append(Violation(j, "parallel_perfect_downbeats", f"ic={iv}"))
    if mode == "strict":
        if j == 0 and (iv not in PERFECT or (not above and m % 12 != scale.tonic)):
            v.append(Violation(0, "start_not_perfect"))
        if j == total - 1 and (iv != 0 or m % 12 != scale.tonic):
            v.append(Violation(j, "end_not_octave_on_tonic"))
        if j == total - 2 and m % 12 != _leading_tone(scale):
            v.append(Violation(j, "no_clausula_vera", "nota antes do fim deve ser a sensivel"))
        if strong and 0 < j < total - 1 and hi == lo:
            v.append(Violation(j, "internal_unison"))
    return v


def check(cf: list[int], cp: list[int], scale: Scale, per: int, above: bool = True,
          mode: str = "strict", sub: list[list[int]] | None = None,
          chord_pcs: list[tuple[int, ...]] | None = None, inner: list | None = None) -> list[Violation]:
    """Verifica um contraponto de `per` notas contra uma (len(cp) == per*(len(cf)-1)+1)."""
    line = flatten(cf, per, sub)
    if len(cp) != len(line):
        return [Violation(-1, "length", f"{len(cp)} != {len(line)}")]
    out: list[Violation] = []
    for j in range(len(line)):
        out += violations_at(line, cp, j, scale, per, above, mode, chord_pcs, inner)
    return out


def _cost(line, cp, j, per, above, center, chord_pcs) -> float:
    m = cp[j]
    strong = j % per == 0
    c = abs(m - center) / 16
    gap = abs(m - line[j])
    if gap > 19:
        c += (gap - 19) / 2
    if chord_pcs is not None and chord_pcs[j] and m % 12 not in chord_pcs[j]:
        c += 3.0 if strong else 0.5
    if j == 0:
        return c
    d = m - cp[j - 1]
    c += 0.0 if _is_step(d) else (2.0 if d == 0 else 0.6 + abs(d) / 4)
    if j >= 2:
        if m == cp[j - 2]:
            c += 0.8  # oscilacao/bordadura repetitiva
        pd = cp[j - 1] - cp[j - 2]
        if abs(pd) > 4 and not (abs(d) <= 2 and d * pd < 0):
            c += 2.0  # salto nao compensado
    if strong and j >= per:
        hi2, lo2 = _pair(line, cp, j - per, above)
        hi, lo = _pair(line, cp, j, above)
        c += _MOTION_COST[motion(hi2, hi, lo2, lo)]
        if harmonic_interval(hi, lo) in PERFECT and j < len(line) - 1:
            c += 1.5
    return c


def beam_search(cf: list[int], scale: Scale, rng: random.Random, per: int, above: bool = True,
                mode: str = "strict", low: int | None = None, high: int | None = None,
                sub: list[list[int]] | None = None, chord_pcs: list[tuple[int, ...]] | None = None,
                beam: int = 24,
                avoid_parallels_with: list[list[int | None]] | None = None,
                checker=None, coster=None,
                prev: tuple[int, int | None] | None = None,
                inner: list | None = None, held_soft: bool = False) -> list[int] | None:
    """Busca em feixe nota a nota sobre a linha achatada; desempate aleatorio por seed.

    `chord_pcs` e `avoid_parallels_with` sao indexados pela linha achatada. `checker(line, cp, j)`
    e `coster(line, cp, j, center)` substituem as regras/custo padrao (ex.: 4a especie)."""
    if checker is None:
        def checker(line_, cp_, j_):
            return violations_at(line_, cp_, j_, scale, per, above, mode, chord_pcs, inner)
    if coster is None:
        def coster(line_, cp_, j_, center_):
            return _cost(line_, cp_, j_, per, above, center_, chord_pcs)
    line = flatten(cf, per, sub)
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
        elif mode == "strict" and total - 1 - per <= j < total - 2:
            # 6o grau elevado (menor melodica ascendente) no grupo da penultima nota do cantus: sem
            # ele nao ha cadencia acima do 2o grau em menor harmonica (ex.: Si-Fa# em La menor)
            extra = ((scale.tonic + 9) % 12,)
        cands = _candidates(scale, low, high, extra)
        if chord_pcs is not None:
            cands = sorted(set(cands) | {m for m in range(low, high + 1) if m % 12 in chord_pcs[j]})
        nxt: list[tuple[float, float, list[int]]] = []
        for cost, seq in states:
            for m in cands:
                if j == 0 and not continues_from(prev, m, avoid_parallels_with):
                    continue
                trial = seq + [m]
                viol = checker(line, trial, j)
                held = 0
                if held_soft and viol:  # regra da nota sustentada como custo (`held_soft`)
                    held = sum(v.rule == "held_dissonance" for v in viol)
                    viol = [v for v in viol if v.rule != "held_dissonance"]
                if viol:
                    continue
                if j and avoid_parallels_with and _parallel_with_others(trial, j, avoid_parallels_with):
                    continue
                nxt.append((cost + coster(line, trial, j, center) + HELD_COST * held, rng.random(), trial))
        if not nxt:
            return None
        nxt.sort(key=lambda x: (x[0], x[1]))
        seen: set[tuple[int, ...]] = set()
        states = []
        for c, _, s in nxt:
            sig = tuple(s[-3:]) if per >= 4 else tuple(s[-2:])  # cambiata depende de 3 notas
            if sig in seen:
                continue
            seen.add(sig)
            states.append((c, s))
            if len(states) == beam:
                break
    return states[0][1]


def strict(cf: list[int], scale: Scale, rng: random.Random, per: int, above: bool = True,
           beam: int = 32) -> list[int] | None:
    """Especie estrita sobre um cantus classico; confirma com o verificador completo."""
    lo = min(cf) + (3 if above else -16)
    hi = max(cf) + (16 if above else -3)
    for b in (beam, beam * 4):
        cp = beam_search(cf, scale, rng, per, above, "strict", lo, hi, beam=b)
        if cp is not None and not check(cf, cp, scale, per, above, "strict"):
            return cp
    return None
