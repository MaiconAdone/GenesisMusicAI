"""Cadeias de Markov de ordem k aprendidas por contagem, com suavização de Lidstone.

P(x | ctx) = (c(ctx, x) + α) / (c(ctx) + α·|V|) — nunca zero para tokens do vocabulário.
Tokens fora do vocabulário são erro (o vocabulário é fixado no treino).
"""

from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from collections.abc import Callable, Hashable, Sequence

ENGINE_VERSION = "0.1.0"
Token = Hashable


class MarkovChain:
    def __init__(self, order: int, vocab: Sequence[Token], alpha: float = 0.1):
        if order < 0:
            raise ValueError("order >= 0")
        if alpha <= 0:
            raise ValueError("alpha > 0")
        self.order = order
        self.vocab = list(dict.fromkeys(vocab))
        self._vset = set(self.vocab)
        self.alpha = alpha
        self.counts: dict[tuple, Counter] = defaultdict(Counter)
        self.n_sequences = 0

    def fit(self, sequences: Sequence[Sequence[Token]]) -> MarkovChain:
        for seq in sequences:
            self._check(seq)
            self.n_sequences += 1
            for i in range(self.order, len(seq)):
                self.counts[tuple(seq[i - self.order:i])][seq[i]] += 1
        return self

    def _check(self, seq: Sequence[Token]) -> None:
        bad = [t for t in seq if t not in self._vset]
        if bad:
            raise ValueError(f"tokens fora do vocabulário: {bad[:5]}")

    def prob(self, context: Sequence[Token], token: Token) -> float:
        ctx = tuple(context[-self.order:]) if self.order else ()
        c = self.counts.get(ctx)
        total = sum(c.values()) if c else 0
        return ((c[token] if c else 0) + self.alpha) / (total + self.alpha * len(self.vocab))

    def distribution(self, context: Sequence[Token]) -> dict[Token, float]:
        return {t: self.prob(context, t) for t in self.vocab}

    def sample(self, rng: random.Random, context: Sequence[Token]) -> Token:
        dist = self.distribution(context)
        return rng.choices(list(dist), weights=list(dist.values()), k=1)[0]

    def n_transitions(self) -> int:
        return sum(sum(c.values()) for c in self.counts.values())


class ContextMarkov:
    """Markov com contexto arbitrário: P(x_i | key(item, i)), Lidstone sobre `vocab`.

    `key(item, i)` deve usar apenas informação disponível antes de x_i (ex.: x_{i-k..i-1} e
    condições da nota i). Permite baselines condicionados (posição métrica, harmonia).
    """

    def __init__(self, key: Callable[[object, int], Hashable], vocab: Sequence[Token],
                 alpha: float = 0.1, target: Callable[[object], Sequence[Token]] = lambda s: s):
        if alpha <= 0:
            raise ValueError("alpha > 0")
        self.key, self.vocab, self.alpha, self.target = key, list(vocab), alpha, target
        self.counts: dict[Hashable, Counter] = defaultdict(Counter)

    def fit(self, items: Sequence[object]) -> ContextMarkov:
        for it in items:
            for i, x in enumerate(self.target(it)):
                self.counts[self.key(it, i)][x] += 1
        return self

    def prob_at(self, item: object, i: int) -> float:
        c = self.counts.get(self.key(item, i))
        total = sum(c.values()) if c else 0
        x = self.target(item)[i]
        return ((c[x] if c else 0) + self.alpha) / (total + self.alpha * len(self.vocab))

    def cross_entropy(self, items: Sequence[object], from_pos: int) -> tuple[float, int]:
        total, n = 0.0, 0
        for it in items:
            for i in range(from_pos, len(self.target(it))):
                total -= math.log2(self.prob_at(it, i))
                n += 1
        return total / n, n


ProbFn = Callable[[Sequence[Token], Token], float]


def cross_entropy(prob: ProbFn, sequences: Sequence[Sequence[Token]], order: int) -> tuple[float, int]:
    """Entropia cruzada média (bits/token) e nº de tokens avaliados.

    Avalia a partir da posição `order` para que modelos de ordens diferentes sejam comparados
    nos mesmos tokens (use o maior `order` da comparação).
    """
    total, n = 0.0, 0
    for seq in sequences:
        for i in range(order, len(seq)):
            p = prob(seq[:i], seq[i])
            if p <= 0:
                return math.inf, n + 1
            total -= math.log2(p)
            n += 1
    return (total / n if n else math.nan), n


def perplexity(prob: ProbFn, sequences: Sequence[Sequence[Token]], order: int) -> float:
    h, _ = cross_entropy(prob, sequences, order)
    return 2 ** h


def tune_alpha(order: int, vocab: Sequence[Token], train: Sequence[Sequence[Token]],
               valid: Sequence[Sequence[Token]],
               grid: Sequence[float] = (0.0001, 0.001, 0.01, 0.03, 0.1, 0.3, 1.0, 3.0),
               eval_order: int | None = None) -> tuple[float, dict[float, float]]:
    """Escolhe α pela menor perplexidade na validação (nunca no teste)."""
    eo = order if eval_order is None else eval_order
    scores = {a: perplexity(MarkovChain(order, vocab, a).fit(train).prob, valid, eo) for a in grid}
    return min(scores, key=scores.get), scores
