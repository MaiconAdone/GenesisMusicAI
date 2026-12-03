"""Motor harmonico: progressoes funcionais por cadeia de Markov, dominantes secundarias
e substituicao de tritono contextual."""

from __future__ import annotations

import random

from scientific_core.music_theory.chords import (
    Chord,
    diatonic_chord,
    secondary_dominant,
    tritone_substitute,
)
from scientific_core.music_theory.scales import Scale

ENGINE_VERSION = "0.1.0"

# Transicoes entre graus (0-based) inspiradas na harmonia funcional: T -> S -> D -> T.
# Pesos heuristicos, nao aprendidos de corpus (documentado em docs/mathematical_models.md).
FUNCTIONAL_MARKOV: dict[int, dict[int, float]] = {
    0: {3: 0.30, 4: 0.20, 5: 0.25, 1: 0.15, 2: 0.10},
    1: {4: 0.70, 6: 0.15, 3: 0.15},
    2: {5: 0.50, 3: 0.40, 1: 0.10},
    3: {4: 0.45, 1: 0.25, 0: 0.20, 6: 0.10},
    4: {0: 0.65, 5: 0.25, 3: 0.10},
    5: {1: 0.40, 3: 0.40, 4: 0.20},
    6: {0: 0.70, 2: 0.30},
}


def _weighted(rng: random.Random, options: dict[int, float]) -> int:
    keys = list(options)
    return rng.choices(keys, weights=[options[k] for k in keys], k=1)[0]


def functional_progression(scale: Scale, length: int, rng: random.Random, sevenths: bool = True,
                           start: int = 0, cadence: bool = True,
                           transitions: dict[int, dict[int, float]] | None = None) -> list[Chord]:
    """Gera `length` acordes; termina em cadencia autentica (V-I) quando cadence=True.

    `transitions` substitui FUNCTIONAL_MARKOV (ex.: tabela aprendida do POP909).
    """
    if length < 1:
        raise ValueError("length >= 1")
    table = FUNCTIONAL_MARKOV if transitions is None else transitions
    harm_scale = scale
    degrees = [start]
    while len(degrees) < length:
        degrees.append(_weighted(rng, table[degrees[-1]]))
    if cadence and length >= 2:
        degrees[-2], degrees[-1] = 4, 0
    chords = []
    for d in degrees:
        # Em menor, o V usa a escala harmonica (sensivel).
        use = Scale(scale.tonic, "harmonic_minor") if d == 4 and scale.name in ("minor", "aeolian") else harm_scale
        ch = diatonic_chord(use, d, sevenths=sevenths or d == 4)
        if d == 4 and ch.quality == "maj":
            ch = Chord(ch.root, "7", ch.function)
        chords.append(ch)
    return chords


def add_secondary_dominants(chords: list[Chord], rng: random.Random, prob: float = 0.35) -> list[Chord]:
    """Substitui o acorde anterior por V7/alvo quando o alvo nao e a tonica e nao e diminuto.

    Percorre de tras para frente para que cada alvo ja esteja definitivo quando avaliado.
    """
    out = list(chords)
    for i in range(len(out) - 1, 0, -1):
        target = out[i]
        if i - 1 == 0 or target.function.upper() == "I" or out[i - 1].tags:
            continue  # preserva tonica inicial e acordes estruturais marcados; V7/I e o proprio V7
        if target.quality in ("dim", "m7b5", "dim7", "aug", "augmaj7") or "secondary_dominant" in target.tags:
            continue
        if rng.random() < prob:
            out[i - 1] = secondary_dominant(target)
    return out


def contextual_tritone_subs(chords: list[Chord], rng: random.Random, prob: float = 0.5) -> list[Chord]:
    """SubV7 apenas quando o dominante resolve uma quinta abaixo (contexto V->alvo).

    Com a substituicao, a raiz passa a descer por semitom ao alvo (cromatismo no baixo).
    """
    out = list(chords)
    for i in range(len(out) - 2, -1, -1):  # de tras para frente: o alvo ja e definitivo
        ch, nxt = out[i], out[i + 1]
        resolves = (ch.root - nxt.root) % 12 == 7
        if "modulation_dominant" in ch.tags:
            continue  # o V7 que estabelece a nova tonalidade e preservado
        if ch.quality == "7" and resolves and rng.random() < prob:
            out[i] = tritone_substitute(ch)
    return out
