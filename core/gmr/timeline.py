"""Consultas temporais sobre faixas da GMR."""

from __future__ import annotations

import bisect

from core.gmr.schema import Note

LEGATO_SLACK = 0.06  # a sintese grava as notas com 95 % da duracao nominal


def sounding_pitch(notes: list[Note], t: float) -> int | None:
    """Altura da nota que soa no instante t (em tempos) numa linha monofonica.

    Vale a nota de inicio mais recente <= t, desde que ainda cubra t (com folga para o legato).
    Ate a v0.17.0 o compositor e o Critico devolviam a *primeira* nota que cobria t: como a folga do
    legato estende a nota anterior alem do inicio da seguinte, numa troca de nota em t vinha a nota
    anterior (68 % dos ataques da contramelodia em 10 composicoes; auditoria de 2026-12-04)."""
    starts = [n.start for n in notes]
    if starts != sorted(starts):
        notes = sorted(notes, key=lambda n: n.start)
        starts = [n.start for n in notes]
    i = bisect.bisect_right(starts, t + 1e-9) - 1
    if i >= 0 and t < notes[i].start + notes[i].duration + LEGATO_SLACK:
        return int(notes[i].pitch)
    return None


Attack = tuple[int, bool, tuple[int, ...], float]  # (altura, tratada pela propria voz, acorde, t - t0)


def attacks_between(notes: list[Note], t0: float, t1: float, chord_at,
                    include_start: bool = False) -> list[Attack]:
    """Ataques de uma linha monofonica em (t0, t1) (ou [t0, t1) com `include_start`).

    'Tratada' = passagem/bordadura da propria linha: a nota chega e sai por grau conjunto (1-2
    semitons) de notas contiguas (fim nominal = duracao/0.95 colado ao inicio da seguinte).
    `chord_at(t)` da as classes do acorde vigente no ataque."""
    ordered = sorted(notes, key=lambda n: n.start)
    out: list[Attack] = []
    for i, n in enumerate(ordered):
        if not ((t0 - 1e-9 <= n.start if include_start else t0 + 1e-9 < n.start) and n.start < t1 - 1e-9):
            continue
        prev = ordered[i - 1] if i else None
        nxt = ordered[i + 1] if i + 1 < len(ordered) else None

        def glued(a, b):
            return a is not None and b is not None and abs(a.start + a.duration / 0.95 - b.start) < LEGATO_SLACK

        treated = (glued(prev, n) and glued(n, nxt) and 1 <= abs(n.pitch - prev.pitch) <= 2
                   and 1 <= abs(nxt.pitch - n.pitch) <= 2)
        out.append((int(n.pitch), treated, tuple(chord_at(n.start)), round(n.start - t0, 6)))
    return out
