"""Genesis Critic: pontuação escalar configurável a partir das métricas objetivas.

Cada componente vai de 0 a 1 e expressa uma PREFERÊNCIA declarada (alvos heurísticos documentados
em docs/decision_log.md), não uma medida de qualidade estética. Restrições explícitas funcionam como
portão: candidatos que violam alguma não competem com os que satisfazem todas.
Dissonância e cromatismo não são penalizados (AGENTS.md, regra 9): não há termo de "notas fora da
escala".
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

SCORE_VERSION = "0.1.0"


def closeness(x: float, target: float, tolerance: float) -> float:
    """1 no alvo, decai linearmente até 0 a `tolerance` de distância."""
    return max(0.0, 1.0 - abs(x - target) / tolerance)


def in_band(x: float, low: float, high: float, tolerance: float) -> float:
    """1 dentro de [low, high]; decai linearmente fora da faixa."""
    if low <= x <= high:
        return 1.0
    d = low - x if x < low else x - high
    return max(0.0, 1.0 - d / tolerance)


@dataclass(frozen=True)
class CriticProfile:
    """Pesos e alvos; todos configuráveis (perfil 'default' documentado)."""
    name: str = "default"
    weights: dict[str, float] = field(default_factory=lambda: {
        "stepwise": 1.0, "motivic_repetition": 1.0, "pitch_entropy": 0.5, "melodic_range": 0.5,
        "voice_leading": 1.0, "harmonic_variety": 0.5, "tension_dynamics": 0.5,
    })
    stepwise_target: float = 0.5            # metade dos movimentos por grau conjunto
    repetition_target: float = 0.35         # reconhecível sem ser mecânico
    entropy_target_ratio: float = 0.85      # da entropia máxima log2(12)
    range_band: tuple[float, float] = (10, 19)  # semitons (cantável)
    voice_leading_max: float = 6.0          # semitons médios por troca → 0
    variety_band: tuple[float, float] = (8, 20)  # símbolos de acorde distintos


def components(metrics: dict, prof: CriticProfile) -> dict[str, float]:
    mel, har = metrics["melody"], metrics["harmony"]
    corr = metrics["form"].get("tension_velocity_correlation")
    return {
        "stepwise": closeness(mel["stepwise_ratio"], prof.stepwise_target, 0.5),
        "motivic_repetition": closeness(mel["motivic_repetition_ratio"], prof.repetition_target, 0.35),
        "pitch_entropy": closeness(mel["pitch_class_entropy_bits"] / math.log2(12),
                                   prof.entropy_target_ratio, 0.5),
        "melodic_range": in_band(mel["range_semitones"], *prof.range_band, tolerance=12),
        "voice_leading": max(0.0, 1.0 - har["mean_voice_leading_semitones"] / prof.voice_leading_max),
        "harmonic_variety": in_band(har["unique_symbols"], *prof.variety_band, tolerance=8),
        "tension_dynamics": 0.5 if corr is None else (corr + 1) / 2,
    }


@dataclass(frozen=True)
class Score:
    passes_constraints: bool
    constraint_satisfaction: float
    objective: float          # média ponderada dos componentes (0..1)
    preference: float         # ajuste pelas avaliações humanas (−1..1, 0 sem dados)
    total: float
    components: dict[str, float]
    failed_constraints: tuple[str, ...]

    def rank_key(self) -> tuple:
        """Ordem: satisfaz restrições > satisfação > total."""
        return (self.passes_constraints, self.constraint_satisfaction, self.total)


def score(metrics: dict, prof: CriticProfile | None = None, preference: float = 0.0,
          preference_weight: float = 0.2) -> Score:
    prof = prof or CriticProfile()
    comps = components(metrics, prof)
    wsum = sum(prof.weights.get(k, 0.0) for k in comps)
    objective = sum(prof.weights.get(k, 0.0) * v for k, v in comps.items()) / wsum
    cons = metrics.get("constraints", {})
    failed = tuple(sorted(k for k, ok in cons.items() if not ok))
    return Score(not failed, float(metrics.get("constraint_satisfaction", 1.0)),
                 round(objective, 4), round(preference, 4),
                 round(objective + preference_weight * preference, 4),
                 {k: round(v, 4) for k, v in comps.items()}, failed)
