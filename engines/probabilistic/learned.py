"""Modelos probabilísticos aprendidos, salvos como JSON em models/markov/ (sem pickle).

Gerados por scripts/train_markov.py; carregados pelo compositor quando
`CompositionParams.harmony_model != "heuristic"`.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

from scientific_core.music_theory.scales import Scale

MODELS_DIR = Path(__file__).resolve().parents[2] / "models" / "markov"
HARMONY_MODELS = {"pop909": "pop909_harmony_v1.json"}


def scale_mode(scale: Scale) -> str:
    """'min' se a escala tem terça menor sobre a tônica (e não maior), senão 'maj'."""
    iv = set(scale.intervals)
    return "min" if 3 in iv and 4 not in iv else "maj"


@cache
def load_harmony_model(name: str) -> dict:
    if name not in HARMONY_MODELS:
        raise ValueError(f"modelo harmônico desconhecido: {name!r} (opções: heuristic, "
                         f"{', '.join(HARMONY_MODELS)})")
    path = MODELS_DIR / HARMONY_MODELS[name]
    if not path.is_file():
        raise FileNotFoundError(f"{path} ausente — rode scripts/train_markov.py")
    return json.loads(path.read_text(encoding="utf-8"))


def degree_transitions(name: str, scale: Scale) -> dict[int, dict[int, float]] | None:
    """Tabela grau→{grau: prob} para o modo da escala; None para 'heuristic'."""
    if name == "heuristic":
        return None
    table = load_harmony_model(name)["modes"][scale_mode(scale)]["transitions"]
    return {int(a): {int(b): p for b, p in row.items()} for a, row in table.items()}
