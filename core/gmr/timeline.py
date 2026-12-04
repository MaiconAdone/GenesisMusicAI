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
