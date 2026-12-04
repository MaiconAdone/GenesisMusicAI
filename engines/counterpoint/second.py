"""Contraponto de 2a especie (duas notas contra uma): interface sobre o motor generico
`florid` com per=2 (so notas de passagem no tempo fraco; sem bordadura nem cambiata).

`cf_weak` permite que a voz dada mude no tempo fraco (contramelodia contra uma melodia real).
Regras: ver `engines/counterpoint/florid.py`.
"""

from __future__ import annotations

import random

from engines.counterpoint import florid
from scientific_core.music_theory.scales import Scale

ENGINE_VERSION = "0.2.0"  # v0.17.1: nota real da melodia, sonoridade antes do ataque, continuidade entre segmentos
PER = 2


def _sub(cf_weak: list[int] | None) -> list[list[int]] | None:
    return None if cf_weak is None else [[w] for w in cf_weak]


def flatten(cf: list[int], cf_weak: list[int] | None = None) -> list[int]:
    """[cf0, w0, cf1, w1, ..., cf_{n-1}] com w_i = cf_weak[i] (padrao: cf[i])."""
    if cf_weak is not None and len(cf_weak) != len(cf) - 1:
        raise ValueError(f"cf_weak deve ter {len(cf) - 1} notas")
    return florid.flatten(cf, PER, _sub(cf_weak))


def violations_at(line, cp, j, scale, above=True, mode="strict", chord_pcs=None):
    return florid.violations_at(line, cp, j, scale, PER, above, mode, chord_pcs)


def check_second_species(cf: list[int], cp: list[int], scale: Scale, above: bool = True,
                         mode: str = "strict", cf_weak: list[int] | None = None,
                         chord_pcs: list[tuple[int, ...]] | None = None) -> list:
    """Verifica um contraponto de 2a especie (len(cp) == 2*len(cf) - 1). Vazio = valido."""
    if cf_weak is not None and len(cf_weak) != len(cf) - 1:
        raise ValueError(f"cf_weak deve ter {len(cf) - 1} notas")
    return florid.check(cf, cp, scale, PER, above, mode, _sub(cf_weak), chord_pcs)


def beam_second_species(cf: list[int], scale: Scale, rng: random.Random, above: bool = True,
                        mode: str = "strict", low: int | None = None, high: int | None = None,
                        cf_weak: list[int] | None = None,
                        chord_pcs: list[tuple[int, ...]] | None = None, beam: int = 24,
                        avoid_parallels_with: list[list[int | None]] | None = None) -> list[int] | None:
    return florid.beam_search(cf, scale, rng, PER, above, mode, low, high, _sub(cf_weak), chord_pcs,
                              beam, avoid_parallels_with)


def strict_second_species(cf: list[int], scale: Scale, rng: random.Random, above: bool = True,
                          beam: int = 32) -> list[int] | None:
    return florid.strict(cf, scale, rng, PER, above, beam)
