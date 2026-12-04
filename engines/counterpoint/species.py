"""Motor de contraponto: 1a especie (nota contra nota), gerador de cantus firmus,
verificador de regras e busca em feixe (beam search) deterministica por seed.

Modos:
- "strict": regras classicas de 1a especie (inicio/fim perfeitos, clausula 7-8, sem 5as/8as
  paralelas ou diretas, sem unissono interno, saltos melodicos permitidos, sem notas repetidas).
- "free": usado na contramelodia do compositor: consonancia, sem paralelas, sem cruzamento,
  saltos permitidos; preferencia (custo) por notas do acorde vigente.
"""

from __future__ import annotations

import itertools
import random
from dataclasses import dataclass

from scientific_core.music_theory.scales import Scale

ENGINE_VERSION = "0.3.0"  # v0.19.0: nota sustentada x ataques da voz dada (held_clash)

CONSONANT = {0, 3, 4, 7, 8, 9}  # classes intervalares harmonicas consonantes (mod 12)
PERFECT = {0, 7}
ALLOWED_LEAPS = {0, 1, 2, 3, 4, 5, 7, 8, 12}  # sem tritono, 6a maior, 7as; 6a menor ascendente tolerada


@dataclass(frozen=True)
class Violation:
    index: int
    rule: str
    detail: str = ""


def harmonic_interval(upper: int, lower: int) -> int:
    return (upper - lower) % 12


def motion(a0: int, a1: int, b0: int, b1: int) -> str:
    da, db = a1 - a0, b1 - b0
    if da == 0 and db == 0:
        return "static"
    if da == 0 or db == 0:
        return "oblique"
    if (da > 0) != (db > 0):
        return "contrary"
    return "parallel" if da == db else "similar"


def _leading_tone(scale: Scale) -> int:
    return (scale.tonic + 11) % 12


# ------------------------------------------------------------------ verificacao

HELD_COST = 20.0  # custo de um choque com a voz dada quando a regra e branda (`held_soft`)


def held_clash(m: int, events, above: bool = True, allow: frozenset | set = frozenset(),
               skip_start: bool = False) -> bool:
    """A nota sustentada `m` choca com algum ataque da voz dada enquanto soa?

    `events`: (altura, tratada, acorde, deslocamento) de `core.gmr.timeline.attacks_between`.
    Aceitos: consonancia; intervalo em `allow` (retardo); nota da voz dada tratada por ela mesma
    (passagem/bordadura por grau conjunto); as duas notas no acorde vigente (dissonancia do proprio
    acorde, ex.: 4a entre vozes superiores, 7a do V7). Cruzamento nunca."""
    for x, treated, pcs, off in events:
        if skip_start and off <= 1e-9:
            continue
        hi, lo = (m, x) if above else (x, m)
        if hi < lo:
            return True
        iv = harmonic_interval(hi, lo)
        if iv in CONSONANT or iv in allow or treated or (pcs and m % 12 in pcs and x % 12 in pcs):
            continue
        return True
    return False


def check_pair(cf: list[int], cp: list[int], scale: Scale, above: bool = True,
               mode: str = "strict", inner: list | None = None) -> list[Violation]:
    """Verifica um contraponto de 1a especie. Retorna lista de violacoes (vazia = valido).
    `inner[i]`: ataques da voz dada enquanto cp[i] soa (contramelodia contra melodia real)."""
    if len(cf) != len(cp):
        return [Violation(-1, "length", f"{len(cf)} != {len(cp)}")]
    v: list[Violation] = []
    n = len(cf)
    hi, lo = (cp, cf) if above else (cf, cp)
    same_imperfect = 0
    for i in range(n):
        iv = harmonic_interval(hi[i], lo[i])
        if hi[i] < lo[i]:
            v.append(Violation(i, "voice_crossing"))
        if inner is not None and held_clash(cp[i], inner[i], above):
            v.append(Violation(i, "held_dissonance"))
        if iv not in CONSONANT:
            v.append(Violation(i, "dissonance", f"ic={iv}"))
        if mode != "free" and abs(hi[i] - lo[i]) > 19:  # no modo free o espacamento e custo
            v.append(Violation(i, "spacing", f"{abs(hi[i] - lo[i])} st"))
        if 0 < i < n - 1 and hi[i] == lo[i] and mode == "strict":
            v.append(Violation(i, "internal_unison"))
        if i > 0:
            leap = abs(cp[i] - cp[i - 1])
            if leap not in ALLOWED_LEAPS:
                v.append(Violation(i, "forbidden_leap", f"{leap} st"))
            if mode == "strict" and leap == 0:
                v.append(Violation(i, "repeated_note"))
            prev_iv = harmonic_interval(hi[i - 1], lo[i - 1])
            mv = motion(hi[i - 1], hi[i], lo[i - 1], lo[i])
            if iv in PERFECT and prev_iv == iv and mv in ("parallel", "similar"):
                v.append(Violation(i, "parallel_perfect", f"ic={iv}"))
            elif mode == "strict" and iv in PERFECT and mv == "similar" and abs(hi[i] - hi[i - 1]) > 2:
                v.append(Violation(i, "direct_perfect"))
            same_imperfect = same_imperfect + 1 if (iv == prev_iv and iv not in PERFECT) else 0
            if same_imperfect >= 3:
                v.append(Violation(i, "too_many_parallel_imperfect"))
    if mode == "strict":
        if harmonic_interval(hi[0], lo[0]) not in PERFECT or (not above and cp[0] % 12 != scale.tonic):
            v.append(Violation(0, "start_not_perfect"))
        if harmonic_interval(hi[-1], lo[-1]) != 0 or cp[-1] % 12 != scale.tonic:
            v.append(Violation(n - 1, "end_not_octave_on_tonic"))
        if n >= 3 and cp[-2] % 12 != _leading_tone(scale):
            v.append(Violation(n - 2, "no_clausula_vera", "penultima deve ser a sensivel"))
    return v


def check_cantus(cf: list[int], scale: Scale) -> list[Violation]:
    v = []
    if cf[0] % 12 != scale.tonic or cf[-1] % 12 != scale.tonic:
        v.append(Violation(0, "cantus_tonic_frame"))
    if len(cf) >= 2 and cf[-2] - cf[-1] not in (1, 2):
        v.append(Violation(len(cf) - 2, "cantus_final_step"))
    for i in range(1, len(cf)):
        if abs(cf[i] - cf[i - 1]) not in ALLOWED_LEAPS - {0}:
            v.append(Violation(i, "cantus_leap"))
    for i in range(2, len(cf)):  # salto > 3a maior compensado por grau conjunto contrario
        a, b = cf[i - 1] - cf[i - 2], cf[i] - cf[i - 1]
        if abs(a) > 4 and not (abs(b) <= 2 and a * b < 0):
            v.append(Violation(i, "cantus_leap_not_recovered"))
    if len(cf) >= 3 and abs(cf[-2] - cf[-3]) > 5:
        v.append(Violation(len(cf) - 2, "cantus_penultimate_leap"))
    if max(cf) - min(cf) > 16:
        v.append(Violation(0, "cantus_range"))
    if cf.count(max(cf)) != 1:
        v.append(Violation(0, "cantus_single_climax"))
    return v


# ------------------------------------------------------------------ geracao

def generate_cantus(scale: Scale, length: int, rng: random.Random, base: int = 60,
                    max_tries: int = 2000) -> list[int]:
    """Cantus firmus em graus conjuntos predominantes, inicio/fim na tonica, final 2->1."""
    if length < 4:
        raise ValueError("length >= 4")
    for _ in range(max_tries):
        degs = [0]
        for _ in range(length - 3):
            step = rng.choices([-1, 1, -2, 2, 3, -3, 4], weights=[5, 5, 2, 2, 1, 1, 1])[0]
            degs.append(degs[-1] + step)
        degs += [1, 0]
        cf = [scale.degree_to_midi(d, base) for d in degs]
        if not check_cantus(cf, scale) and len(set(itertools.pairwise(cf))) == length - 1:
            return cf
    raise RuntimeError("cantus firmus nao encontrado")


def _candidates(scale: Scale, low: int, high: int, extra_pcs: tuple[int, ...] = ()) -> list[int]:
    return [m for m in range(low, high + 1) if scale.contains(m) or m % 12 in extra_pcs]


def beam_counterpoint(cf: list[int], scale: Scale, rng: random.Random, above: bool = True,
                      mode: str = "strict", low: int | None = None, high: int | None = None,
                      chord_pcs: list[tuple[int, ...]] | None = None, beam: int = 24,
                      fixed_first: int | None = None,
                      avoid_parallels_with: list[list[int | None]] | None = None,
                      prev: tuple[int, int | None] | None = None,
                      inner: list | None = None, held_soft: bool = False) -> list[int] | None:
    """Busca em feixe: expande cada estado com notas que nao violam regras locais e mantem os
    `beam` melhores por custo (com desempate aleatorio deterministico por seed).

    `avoid_parallels_with`: outras vozes (ex.: baixo) com as quais 5as/8as paralelas sao proibidas.
    `prev`: (nota, baixo) imediatamente anterior ao segmento (segmento contiguo ao anterior): a
    primeira nota obedece aos saltos permitidos e nao forma 5a/8a paralela com o baixo.
    """
    n = len(cf)
    if low is None or high is None:
        c = (min(cf) + max(cf)) // 2 + (9 if above else -9)
        low, high = c - 10, c + 10
    center = (low + high) / 2
    lt = _leading_tone(scale)
    states: list[tuple[float, list[int]]] = [(0.0, [])]
    for i in range(n):
        extra = (lt,) if (mode == "strict" and i == n - 2) else ()
        cands = _candidates(scale, low, high, extra)
        if chord_pcs is not None:
            cands = sorted(set(cands) | {m for m in range(low, high + 1) if m % 12 in chord_pcs[i]})
        nxt: list[tuple[float, float, list[int]]] = []
        for cost, seq in states:
            for m in cands:
                if fixed_first is not None and i == 0 and m != fixed_first:
                    continue
                if i == 0 and not continues_from(prev, m, avoid_parallels_with):
                    continue
                clash = inner is not None and held_clash(m, inner[i], above)
                if clash and not held_soft:
                    continue
                trial = seq + [m]
                viol = _local_violations(cf[: i + 1], trial, scale, above, mode, i == n - 1, i, n)
                if viol or (i and avoid_parallels_with and
                            _parallel_with_others(trial, i, avoid_parallels_with)):
                    continue
                c = cost + _step_cost(cf, trial, i, above, mode, center, chord_pcs) + HELD_COST * clash
                nxt.append((c, rng.random(), trial))
        if not nxt:
            return None
        nxt.sort(key=lambda x: (x[0], x[1]))
        # diversidade: no maximo um estado por (penultima, ultima) nota -> evita feixe colapsado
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


def continues_from(prev: tuple[int, int | None] | None, m: int,
                   others: list[list[int | None]] | None) -> bool:
    """A primeira nota `m` de um segmento pode seguir a nota anterior `prev` = (nota, baixo)?"""
    if prev is None:
        return True
    p, pb = prev
    if abs(m - p) not in ALLOWED_LEAPS:
        return False
    b0 = others[0][0] if others else None
    if isinstance(b0, tuple):  # (baixo logo antes do ataque, baixo no ataque)
        pb, b0 = b0
    if pb is None or b0 is None or m == p or b0 == pb:
        return True
    return not ((p - pb) % 12 == (m - b0) % 12 in PERFECT and (m - p) * (b0 - pb) > 0)


def _parallel_with_others(cp: list[int], i: int, others: list[list]) -> bool:
    """5a/8a paralela entre a sonoridade anterior e a do ataque i com alguma das outras vozes.

    Cada linha traz, por posicao, a nota da outra voz (int/None) ou o par (nota logo antes do
    ataque, nota no ataque): com o par, a sonoridade anterior e a nota cp[i-1] ainda soando sobre
    a outra voz imediatamente antes de i (a outra voz pode ter mudado no meio da nota de cp)."""
    for line in others:
        if isinstance(line[i], tuple):
            a, b = line[i]
        else:
            a, b = line[i - 1], line[i]
        if a is None or b is None or a == b or cp[i] == cp[i - 1]:
            continue
        iv0, iv1 = (cp[i - 1] - a) % 12, (cp[i] - b) % 12
        if iv0 == iv1 and iv1 in PERFECT and (cp[i] - cp[i - 1]) * (b - a) > 0:
            return True
    return False


def _local_violations(cf, cp, scale, above, mode, is_last, i, n) -> list[Violation]:
    """Verifica apenas as regras que envolvem a posicao i (e as de fronteira cabiveis)."""
    k = len(cp)
    window = max(0, k - 4)
    sub_cf, sub_cp = cf[window:k], cp[window:k]
    v = check_pair(sub_cf, sub_cp, scale, above, mode="free" if mode == "free" else "partial")
    v = [x for x in v if x.index == len(sub_cp) - 1]
    if mode == "strict":
        hi, lo = (cp[i], cf[i]) if above else (cf[i], cp[i])
        iv = harmonic_interval(hi, lo)
        if 0 < i and not is_last and hi == lo:
            v.append(Violation(i, "internal_unison"))
        if i > 0 and cp[i] == cp[i - 1]:
            v.append(Violation(i, "repeated_note"))
        if i > 0:
            prev_hi, prev_lo = (cp[i - 1], cf[i - 1]) if above else (cf[i - 1], cp[i - 1])
            if iv in PERFECT and motion(prev_hi, hi, prev_lo, lo) == "similar" and abs(hi - prev_hi) > 2:
                v.append(Violation(i, "direct_perfect"))
        if i == 0 and (iv not in PERFECT or (not above and cp[0] % 12 != scale.tonic)):
            v.append(Violation(0, "start_not_perfect"))
        if is_last and (iv != 0 or cp[i] % 12 != scale.tonic):
            v.append(Violation(i, "end"))
        if i == n - 2 and cp[i] % 12 != _leading_tone(scale):
            v.append(Violation(i, "no_clausula_vera"))
    return v


def _step_cost(cf, cp, i, above, mode, center, chord_pcs) -> float:
    c = abs(cp[i] - center) / 16
    gap = abs(cp[i] - cf[i])
    if gap > 19:
        c += (gap - 19) / 2
    if i >= 2 and cp[i] == cp[i - 2]:
        c += 1.0  # evita oscilacao bordadura repetitiva
    if i == 0:
        return c
    leap = abs(cp[i] - cp[i - 1])
    c += 0 if leap <= 2 else 1 + leap / 4
    hi0, hi1, lo0, lo1 = (cp[i - 1], cp[i], cf[i - 1], cf[i]) if above else (cf[i - 1], cf[i], cp[i - 1], cp[i])
    mv = motion(hi0, hi1, lo0, lo1)
    c += {"contrary": 0.0, "oblique": 0.5, "similar": 1.0, "parallel": 1.2, "static": 2.0}[mv]
    iv = harmonic_interval(hi1, lo1)
    if iv in PERFECT and 0 < i < len(cf) - 1:
        c += 1.5
    if leap == 0:
        c += 2.0
    if i >= 2:
        prev_leap = cp[i - 1] - cp[i - 2]
        if abs(prev_leap) > 4 and not (abs(cp[i] - cp[i - 1]) <= 2 and (cp[i] - cp[i - 1]) * prev_leap < 0):
            c += 2.0  # salto nao compensado
    if chord_pcs is not None and cp[i] % 12 not in chord_pcs[i]:
        c += 3.0
    return c


def strict_counterpoint(cf: list[int], scale: Scale, rng: random.Random, above: bool = True,
                        beam: int = 32) -> list[int] | None:
    """1a especie estrita; tenta oitavas de inicio validas e confirma com o verificador completo."""
    base_lo = min(cf) + (3 if above else -16)
    base_hi = max(cf) + (16 if above else -3)
    for b in (beam, beam * 4):
        cp = beam_counterpoint(cf, scale, rng, above, "strict", base_lo, base_hi, beam=b)
        if cp is not None and not check_pair(cf, cp, scale, above, "strict"):
            return cp
    return None
