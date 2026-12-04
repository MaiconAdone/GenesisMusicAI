"""Contraponto de 5a especie (florido): mistura de minimas, seminimas, colcheias (em pares) e sincopas
com retardo, contra uma nota do cantus por compasso de 4 tempos.

Grade em colcheias: cada nota do cantus ocupa PER=8 posicoes; `sub[i]` (3 notas) e a voz dada no
2o, 3o e 4o tempos (contramelodia contra uma melodia real; padrao: cantus mantido). A linha achatada
tem 8*(n-1)+1 posicoes; a ultima e a nota final.

O contraponto e uma lista de notas (posicao, duracao, altura) em colcheias. Ritmos por posicao q no
compasso (RHYTHMS): q=0 -> minima ou seminima; q=2/6 -> seminima ou par de colcheias; q=4 -> minima,
seminima ou minima ligada ao compasso seguinte (sincopa); a final e uma semibreve.

Regras (ambos os modos):
- ataque no tempo 1 consonante; nota de minima ou mais longa consonante ao atacar;
- ataque dissonante (ou, no modo "free" com `chord_pcs`, fora do acorde fora dos tempos 1 e 3) so em
  seminima/colcheia, chegando e saindo por grau conjunto (passagem ou bordadura);
- colcheias chegam e saem por grau conjunto;
- nota sustentada consonante em cada tempo em que soa, exceto a ligada sobre a barra: ali pode ser
  retardo (acima 7-6, 4-3, 9-8; abaixo 2-3), resolvido por grau descendente numa consonancia;
- saltos de ALLOWED_LEAPS; sem 5as/8as paralelas entre ataques consecutivos (sonoridade logo antes
  do ataque -> ataque) nem entre tempos 1 consecutivos.
Modo "strict" acrescenta: inicio perfeito (abaixo: na tonica), fim em unissono/8a na tonica, nota
antes da final = sensivel (subtonica na cadencia frigia), sem nota repetida, sem unissono interno no
tempo 1, espacamento maximo de 19 semitons.
"""

from __future__ import annotations

import itertools
import random

from engines.counterpoint.fourth import SUSPENSIONS_ABOVE, SUSPENSIONS_BELOW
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

ENGINE_VERSION = "0.2.0"  # v0.19.0: voz dada por colcheia, ataques sob nota sustentada (held_clash)
PER = 8  # colcheias por nota do cantus
RHYTHMS = {0: (4, 2), 2: (2, 1), 3: (1,), 4: (4, 2, 8), 6: (2, 1), 7: (1,)}
Note5 = tuple[int, int, int]  # (posicao, duracao, altura), em colcheias
_MOTION_COST = {"contrary": 0.0, "oblique": 0.5, "similar": 1.0, "parallel": 1.2, "static": 2.0}
_RHYTHM_COST = {8: 0.9, 4: 0.1, 2: 0.25, 1: 0.35}


def flatten(cf: list[int], sub: list[list[int]] | None = None) -> list[int]:
    """Voz dada em cada colcheia. `sub[i]` com 3 notas (2o-4o tempos: [cf0 x2, s0 x2, s1 x2, s2 x2,
    cf1 x2, ...]) ou com 7 notas (cada colcheia apos o tempo 1: [cf0, s0, s1, ..., s6, cf1, ...])."""
    n = len(cf)
    if n < 2:
        raise ValueError("cantus com >= 2 notas")
    if sub is None:
        sub = [[c] * 3 for c in cf[:-1]]
    if len(sub) != n - 1 or any(len(s) not in (3, 7) for s in sub):
        raise ValueError(f"sub deve ter {n - 1} grupos de 3 ou 7 notas")
    line: list[int] = []
    for c, s in zip(cf, sub, strict=False):
        line += [c, *s] if len(s) == 7 else [x for x in (c, *s) for _ in (0, 1)]
    return line + [cf[-1]]


def _hl(line: list[int], m: int, p: int, above: bool) -> tuple[int, int]:
    return (m, line[p]) if above else (line[p], m)


def _needs(line, m, p, above, chord_pcs, chord: bool = True) -> bool:
    """Dissonante com a voz dada (ou, se `chord`, fora do acorde) na posicao p."""
    if harmonic_interval(*_hl(line, m, p, above)) not in CONSONANT:
        return True
    return chord and chord_pcs is not None and bool(chord_pcs[p]) and m % 12 not in chord_pcs[p]


def _is_step(d: int) -> bool:
    return 1 <= abs(d) <= 2


def is_tie(note: Note5) -> bool:
    """Minima do tempo 3 ligada ao compasso seguinte (sincopa)."""
    return note[0] % PER == 4 and note[1] == PER


def is_suspension(line, note: Note5, above: bool, chord_pcs) -> bool:
    """Sincopa que exige resolucao (dissonante ou fora do acorde depois da barra)."""
    if not is_tie(note):
        return False
    bar = note[0] + 4
    return any(_needs(line, note[2], h, above, chord_pcs) for h in (bar, bar + 2) if h < len(line))


def _treated(line, note: Note5, above: bool, chord_pcs) -> bool:
    """Ataque fora do tempo 1 que exige tratamento melodico (passagem/bordadura)."""
    p, _, m = note
    q = p % PER
    if q == 0 or p == len(line) - 1:
        return False
    return _needs(line, m, p, above, chord_pcs, chord=q != 4)


def cadence_pc(line: list[int], scale: Scale) -> int:
    """Nota antes da final: sensivel, ou subtonica quando o cantus chega a tonica por semitom
    descendente (cadencia frigia)."""
    if (line[-PER - 1] - line[-1]) % 12 == 1:
        return (scale.tonic + 10) % 12
    return _leading_tone(scale)


def _pitch_at(notes: list[Note5], k: int, pos: int) -> int:
    """Altura de cp que soa na posicao `pos` (procurando de notes[k] para tras)."""
    while notes[k][0] > pos:
        k -= 1
    return notes[k][2]


def violations(line: list[int], notes: list[Note5], k: int, scale: Scale, above: bool = True,
               mode: str = "strict", chord_pcs: list[tuple[int, ...]] | None = None,
               inner: list | None = None) -> list[Violation]:
    """Regras que envolvem a nota k (e a saida da nota k-1), dado notes[:k+1].

    `inner[h]` (contramelodia): ataques da voz dada em [t_h, t_h + colcheia) (na final, enquanto ela
    soa), de `core.gmr.timeline.attacks_between`; com ele, a nota sustentada e verificada contra
    cada ataque por `held_clash` (no lugar da consonancia simples em cada tempo)."""
    total = len(line)
    p, d, m = notes[k]
    q = p % PER
    final = p == total - 1
    strict = mode == "strict"
    hi, lo = _hl(line, m, p, above)
    iv = harmonic_interval(hi, lo)
    v: list[Violation] = []
    if hi < lo:
        v.append(Violation(p, "voice_crossing"))
    if strict and abs(hi - lo) > 19:
        v.append(Violation(p, "spacing", f"{abs(hi - lo)} st"))
    if (q == 0 or final or d >= 4) and iv not in CONSONANT:
        v.append(Violation(p, "dissonance", f"ic={iv}"))
    if strict and q == 0 and 0 < p < total - 1 and hi == lo:
        v.append(Violation(p, "internal_unison"))
    if inner is not None:
        susp = SUSPENSIONS_ABOVE if above else SUSPENSIONS_BELOW
        for h in range(p, p + 1 if final else min(p + d, total)):
            allow = susp if is_tie(notes[k]) and h >= p + 4 else ()
            if held_clash(m, inner[h], above, allow, skip_start=h == p):
                v.append(Violation(h, "held_dissonance"))
    elif not final:
        for h in range(p + 2, min(p + d, total), 2):  # tempos em que a nota continua soando
            hh, hl = _hl(line, m, h, above)
            ivh = harmonic_interval(hh, hl)
            if hh < hl:
                v.append(Violation(h, "voice_crossing"))
            if ivh in CONSONANT:
                continue
            if is_tie(notes[k]) and h >= p + 4:
                if ivh not in (SUSPENSIONS_ABOVE if above else SUSPENSIONS_BELOW):
                    v.append(Violation(h, "bad_suspension", f"ic={ivh}"))
            else:
                v.append(Violation(h, "held_dissonance", f"ic={ivh}"))
    if k > 0:
        pp, pd, pm = notes[k - 1]
        leap = abs(m - pm)
        if leap not in ALLOWED_LEAPS:
            v.append(Violation(p, "forbidden_leap", f"{leap} st"))
        if ((d == 1 and not final) or pd == 1) and not _is_step(m - pm):
            v.append(Violation(p, "eighth_not_by_step"))
        if strict and leap == 0:
            v.append(Violation(p, "repeated_note"))
        if _treated(line, notes[k], above, chord_pcs) and not _is_step(m - pm):
            v.append(Violation(p, "dissonance_not_by_step"))
        if k >= 2 and _treated(line, notes[k - 1], above, chord_pcs):
            ppm = notes[k - 2][2]
            d0, d1 = pm - ppm, m - pm
            if not (_is_step(d1) and (d0 * d1 > 0 or m == ppm)):
                v.append(Violation(pp, "not_passing_tone"))
        if is_suspension(line, notes[k - 1], above, chord_pcs) and \
                (m - pm not in (-1, -2) or iv not in CONSONANT):
            v.append(Violation(p, "suspension_not_resolved"))
        # sonoridade logo antes do ataque (pm ainda soa sobre line[p-1]) -> sonoridade do ataque
        ph, pl = _hl(line, pm, p - 1, above)
        if m != pm and iv in PERFECT and harmonic_interval(ph, pl) == iv and \
                motion(ph, hi, pl, lo) in ("parallel", "similar"):
            v.append(Violation(p, "parallel_perfect", f"ic={iv}"))
    # tempos 1 consecutivos (inclusive o tempo 1 de uma nota ligada)
    downbeats = [p] if q == 0 else ([p + 4] if is_tie(notes[k]) and p + 4 < total else [])
    for h in downbeats:
        if h < PER:
            continue
        x = _pitch_at(notes, k, h - PER)
        h0, l0 = _hl(line, x, h - PER, above)
        h1, l1 = _hl(line, m, h, above)
        ivh = harmonic_interval(h1, l1)
        if ivh in PERFECT and harmonic_interval(h0, l0) == ivh and \
                motion(h0, h1, l0, l1) in ("parallel", "similar"):
            v.append(Violation(h, "parallel_perfect_downbeats", f"ic={ivh}"))
    if strict:
        if p == 0 and (iv not in PERFECT or (not above and m % 12 != scale.tonic)):
            v.append(Violation(0, "start_not_perfect"))
        if final:
            if iv != 0 or m % 12 != scale.tonic:
                v.append(Violation(p, "end_not_octave_on_tonic"))
            if k and notes[k - 1][2] % 12 != cadence_pc(line, scale):
                v.append(Violation(notes[k - 1][0], "no_clausula_vera"))
    return v


def rhythm_errors(notes: list[Note5], total: int) -> list[Violation]:
    """Gramatica ritmica: notas contiguas a partir de 0, duracoes de RHYTHMS, final em total-1."""
    v: list[Violation] = []
    if not notes or notes[0][0] != 0:
        return [Violation(0, "rhythm", "deve comecar na posicao 0")]
    for a, b in itertools.pairwise(notes):
        if a[1] not in RHYTHMS.get(a[0] % PER, ()):
            v.append(Violation(a[0], "rhythm", f"duracao {a[1]} em q={a[0] % PER}"))
        if b[0] != a[0] + a[1]:
            v.append(Violation(b[0], "rhythm", "notas nao contiguas"))
    if notes[-1][0] != total - 1:
        v.append(Violation(notes[-1][0], "rhythm", "final fora do lugar"))
    return v


def check(cf: list[int], notes: list[Note5], scale: Scale, above: bool = True, mode: str = "strict",
          sub: list[list[int]] | None = None, chord_pcs: list[tuple[int, ...]] | None = None,
          inner: list | None = None) -> list[Violation]:
    """Verifica uma 5a especie (ritmo e regras). Vazio = valido."""
    line = flatten(cf, sub)
    errs = rhythm_errors(notes, len(line))
    if errs:
        return errs
    out: list[Violation] = []
    for k in range(len(notes)):
        out += violations(line, notes, k, scale, above, mode, chord_pcs, inner)
    return out


def _cost(line, notes, k, above, center, chord_pcs) -> float:
    p, d, m = notes[k]
    q = p % PER
    c = abs(m - center) / 16 * max(d, 2) / 4
    gap = abs(m - line[p])
    if gap > 19:
        c += (gap - 19) / 2
    if chord_pcs is not None and chord_pcs[p] and m % 12 not in chord_pcs[p]:
        c += 3.0 if q == 0 else (1.5 if q == 4 else 0.5)
    if p < len(line) - 1:
        c += _RHYTHM_COST[d]
        if is_suspension(line, notes[k], above, chord_pcs):
            c -= 0.3
    if k == 0:
        return c
    pm = notes[k - 1][2]
    dd = m - pm
    c += 0.0 if _is_step(dd) else (2.0 if dd == 0 else 0.6 + abs(dd) / 4)
    if k >= 2:
        ppm = notes[k - 2][2]
        if m == ppm and d > 1:
            c += 0.8
        pdd = pm - ppm
        if abs(pdd) > 4 and not (abs(dd) <= 2 and dd * pdd < 0):
            c += 2.0  # salto nao compensado
        if d == notes[k - 1][1] == notes[k - 2][1] and d in (2, 4):
            c += 0.5  # monotonia ritmica
    if q == 0 and p >= PER:
        x = _pitch_at(notes, k, p - PER)
        h0, l0 = _hl(line, x, p - PER, above)
        h1, l1 = _hl(line, m, p, above)
        c += _MOTION_COST[motion(h0, h1, l0, l1)]
        if harmonic_interval(h1, l1) in PERFECT and p < len(line) - 1:
            c += 1.5
    return c


def beam_search(cf: list[int], scale: Scale, rng: random.Random, above: bool = True,
                mode: str = "strict", low: int | None = None, high: int | None = None,
                sub: list[list[int]] | None = None, chord_pcs: list[tuple[int, ...]] | None = None,
                beam: int = 24, avoid_parallels_with: list[list] | None = None,
                prev: tuple[int, int | None] | None = None,
                inner: list | None = None, held_soft: bool = False) -> list[Note5] | None:
    """Busca em feixe sincronizada por posicao (colcheia): cada estado que chega a uma posicao
    escolhe duracao e altura da proxima nota. `chord_pcs` e `avoid_parallels_with` sao indexados
    pela linha em colcheias; desempate aleatorio por seed."""
    line = flatten(cf, sub)
    total = len(line)
    if chord_pcs is not None and len(chord_pcs) != total:
        raise ValueError(f"chord_pcs deve ter {total} entradas")
    if avoid_parallels_with and any(len(o) != total for o in avoid_parallels_with):
        raise ValueError(f"avoid_parallels_with deve ter {total} entradas por linha")
    if low is None or high is None:
        c0 = (min(line) + max(line)) // 2 + (9 if above else -9)
        low, high = c0 - 10, c0 + 10
    center = (low + high) / 2
    cad = cadence_pc(line, scale)
    buckets: dict[int, list[tuple[float, float, list[Note5]]]] = {0: [(0.0, 0.0, [])]}
    finals: list[tuple[float, float, list[Note5]]] = []
    for p in range(total):
        states = buckets.pop(p, None)
        if not states:
            continue
        states.sort(key=lambda x: (x[0], x[1]))
        kept: list[tuple[float, list[Note5]]] = []
        seen: set = set()
        for c, _, s in states:
            sig = tuple(s[-3:])
            if sig in seen:
                continue
            seen.add(sig)
            kept.append((c, s))
            if len(kept) == beam:
                break
        durs = (PER,) if p == total - 1 else tuple(d for d in RHYTHMS[p % PER] if p + d <= total - 1)
        extra: tuple[int, ...] = ()
        if mode == "strict" and p >= total - 1 - PER:
            extra = (cad, (scale.tonic + 9) % 12)  # sensivel/subtonica e 6o grau elevado na cadencia
        cands = _candidates(scale, low, high, extra)
        if chord_pcs is not None:
            cands = sorted(set(cands) | {x for x in range(low, high + 1) if x % 12 in chord_pcs[p]})
        for cost, seq in kept:
            for d in durs:
                for m in cands:
                    if p == 0 and not continues_from(prev, m, avoid_parallels_with):
                        continue
                    trial = seq + [(p, d, m)]
                    k = len(trial) - 1
                    viol = violations(line, trial, k, scale, above, mode, chord_pcs, inner)
                    held = 0
                    if held_soft and viol:  # regra da nota sustentada como custo
                        held = sum(v.rule == "held_dissonance" for v in viol)
                        viol = [v for v in viol if v.rule != "held_dissonance"]
                    if viol:
                        continue
                    if k and avoid_parallels_with and _parallel_with_others(
                            [seq[-1][2], m], 1, [[o[seq[-1][0]], o[p]] for o in avoid_parallels_with]):
                        continue
                    item = (cost + _cost(line, trial, k, above, center, chord_pcs) + HELD_COST * held,
                            rng.random(), trial)
                    if p == total - 1:
                        finals.append(item)
                    else:
                        buckets.setdefault(p + d, []).append(item)
    if not finals:
        return None
    finals.sort(key=lambda x: (x[0], x[1]))
    return finals[0][2]


def strict_fifth_species(cf: list[int], scale: Scale, rng: random.Random, above: bool = True,
                         beam: int = 32) -> list[Note5] | None:
    """5a especie estrita sobre um cantus classico; confirma com o verificador completo."""
    lo = min(cf) + (3 if above else -16)
    hi = max(cf) + (16 if above else -3)
    for b in (beam, beam * 4):
        cp = beam_search(cf, scale, rng, above, "strict", lo, hi, beam=b)
        if cp is not None and not check(cf, cp, scale, above, "strict"):
            return cp
    return None


def suspensions(line: list[int], notes: list[Note5], above: bool = True,
                chord_pcs: list[tuple[int, ...]] | None = None) -> int:
    """Numero de retardos (sincopas que exigem resolucao)."""
    return sum(is_suspension(line, n, above, chord_pcs) for n in notes)


def rhythm_profile(notes: list[Note5]) -> dict[str, int]:
    """Contagem de notas por valor (sem a final): minimas, seminimas, colcheias e sincopas."""
    body = notes[:-1]
    return {"halves": sum(d == 4 for _, d, _ in body), "quarters": sum(d == 2 for _, d, _ in body),
            "eighths": sum(d == 1 for _, d, _ in body), "ties": sum(is_tie(n) for n in body)}
