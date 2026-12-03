"""Genesis Resource Manager: o que pode ser usado nesta máquina, sem carregar nada pesado."""

from __future__ import annotations

import importlib.util
from dataclasses import dataclass
from pathlib import Path

from engines.probabilistic.learned import HARMONY_MODELS, MODELS_DIR

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Resources:
    harmony_models: tuple[str, ...]   # sempre inclui "heuristic"
    rhythm_models: tuple[str, ...]    # sempre inclui "cells"
    notes: tuple[str, ...]            # por que algo ficou indisponível


def detect(rhythm_checkpoint: str = "checkpoints/rhythm/genesis_rhythm_v2_small_cond.pt") -> Resources:
    notes = []
    harmony = ["heuristic"]
    for name, fname in HARMONY_MODELS.items():
        if (MODELS_DIR / fname).is_file():
            harmony.append(name)
        else:
            notes.append(f"modelo harmônico {name}: {fname} ausente")
    rhythm = ["cells"]
    ck = Path(rhythm_checkpoint)
    ck = ck if ck.is_absolute() else ROOT / ck
    if importlib.util.find_spec("torch") is None:
        notes.append("ritmo neural: PyTorch não instalado")
    elif not ck.is_file():
        notes.append(f"ritmo neural: checkpoint ausente ({ck.name})")
    else:
        rhythm.append("neural")
    return Resources(tuple(harmony), tuple(rhythm), tuple(notes))
