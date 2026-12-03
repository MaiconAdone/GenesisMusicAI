"""Baseline probabilístico (Fase 3): Markov aprendido do POP909 × pesos heurísticos.

Split por canção (seed 0, 80/10/10); α escolhido na validação; números finais só no teste.
Saídas: outputs/experiments/markov_pop909/report.json, models/markov/pop909_harmony_v1.json e
registro na memória (tabela experiments).

  .venv\\Scripts\\python.exe scripts\\train_markov.py [--no-memory]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.data.pop909 import (
    DATASET_ID,
    DATASET_SHA256,
    DEFAULT_ROOT,
    load_song,
    song_ids,
    split_ids,
)
from core.memory.store import DEFAULT_DB, GenesisMemory
from engines.harmonic.progression import FUNCTIONAL_MARKOV
from engines.probabilistic.corpus_tokens import (
    DEGREES,
    DURATIONS,
    INTERVALS,
    RICH_VOCAB,
    harmony_sequences,
    melody_sequences,
)
from engines.probabilistic.markov import MarkovChain, cross_entropy, tune_alpha

SPLIT_SEED = 0
MODEL_PATH = ROOT / "models" / "markov" / "pop909_harmony_v1.json"
EVAL_ORDER = 2  # todos os modelos avaliados nos mesmos tokens (a partir da 3ª posição)


def heuristic_prob(eps: float):
    def p(ctx, tok):
        h = FUNCTIONAL_MARKOV[ctx[-1]].get(tok, 0.0)
        return (1 - eps) * h + eps / len(DEGREES)
    return p


def compare(train, valid, test, vocab, extra: dict | None = None) -> dict:
    """Uniforme, ordens 0–2 (α na validação) e modelos extras, no mesmo conjunto de tokens."""
    res = {"uniform": {"bits": round(cross_entropy(lambda c, t: 1 / len(vocab), test,
                                                   EVAL_ORDER)[0], 4)}}
    for order in (0, 1, 2):
        alpha, _ = tune_alpha(order, vocab, train, valid, eval_order=EVAL_ORDER)
        m = MarkovChain(order, vocab, alpha).fit(train)
        h, n = cross_entropy(m.prob, test, EVAL_ORDER)
        res[f"order{order}"] = {"alpha": alpha, "bits": round(h, 4)}
        res["n_test_tokens"] = n
    for name, fn in (extra or {}).items():
        res[name] = {"bits": round(cross_entropy(fn, test, EVAL_ORDER)[0], 4)}
    for v in res.values():
        if isinstance(v, dict):
            v["perplexity"] = round(2 ** v["bits"], 3)
    res["n_train_seqs"], res["n_test_seqs"] = len(train), len(test)
    return res


def transition_table(m: MarkovChain) -> dict[str, dict[str, float]]:
    """Ordem 1 sem auto-transição (o compositor nunca repete o grau), renormalizada."""
    out = {}
    for a in DEGREES:
        row = {b: m.prob([a], b) for b in DEGREES if b != a}
        s = sum(row.values())
        out[str(a)] = {str(b): round(p / s, 6) for b, p in row.items()}
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--no-memory", action="store_true")
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = ap.parse_args()
    t0 = time.perf_counter()
    ids = song_ids()
    split = split_ids(ids, seed=SPLIT_SEED)
    songs = {i: load_song(DEFAULT_ROOT / i) for i in ids}
    t_load = time.perf_counter() - t0

    def gather(part, fn):
        return [x for i in split[part] for x in fn(songs[i])]

    report: dict = {"created_at": datetime.now(UTC).isoformat(timespec="seconds"),
                    "dataset": DATASET_ID, "dataset_sha256": DATASET_SHA256,
                    "split_seed": SPLIT_SEED, "split_sizes": {k: len(v) for k, v in split.items()},
                    "eval_from_position": EVAL_ORDER, "metric": "bits/token (teste); menor é melhor"}
    tables = {}
    for mode in ("maj", "min"):
        def hs(s, mode=mode):
            return harmony_sequences(s, "degree")[mode]
        tr, va, te = gather("train", hs), gather("valid", hs), gather("test", hs)
        eps_scores = {e: cross_entropy(heuristic_prob(e), va, EVAL_ORDER)[0]
                      for e in (0.01, 0.03, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)}
        eps = min(eps_scores, key=eps_scores.get)
        report[f"harmony_degree_{mode}"] = compare(tr, va, te, DEGREES,
                                                   {f"heuristic(eps={eps})": heuristic_prob(eps)})
        alpha = report[f"harmony_degree_{mode}"]["order1"]["alpha"]
        m1 = MarkovChain(1, DEGREES, alpha).fit(tr + va)  # modelo final: treino + validação
        tables[mode] = {"alpha": alpha, "transitions": transition_table(m1),
                        "n_transitions": m1.n_transitions()}

        def hr(s, mode=mode):
            return harmony_sequences(s, "rich")[mode]
        report[f"harmony_rich_{mode}"] = compare(gather("train", hr), gather("valid", hr),
                                                 gather("test", hr), RICH_VOCAB)
    mel_tr, mel_va, mel_te = (gather(p, melody_sequences) for p in ("train", "valid", "test"))
    report["melody_interval"] = compare([a for a, _ in mel_tr], [a for a, _ in mel_va],
                                        [a for a, _ in mel_te], INTERVALS)
    report["melody_duration"] = compare([d for _, d in mel_tr], [d for _, d in mel_va],
                                        [d for _, d in mel_te], list(DURATIONS))
    report["seconds"] = {"load": round(t_load, 1), "total": round(time.perf_counter() - t0, 1)}

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    MODEL_PATH.write_text(json.dumps({
        "name": "pop909_harmony", "version": "1", "engine": "markov order 1, Lidstone",
        "dataset": DATASET_ID, "dataset_license": "MIT (Music X Lab, 2020)",
        "dataset_sha256": DATASET_SHA256, "split_seed": SPLIT_SEED,
        "trained_on": "train+valid", "token": "grau diatônico 0-6 da raiz (sem repetição)",
        "modes": tables}, indent=2, ensure_ascii=False), encoding="utf-8")
    out = ROOT / "outputs" / "experiments" / "markov_pop909" / "report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    if not args.no_memory:
        GenesisMemory(args.db).record_experiment(
            "markov_pop909_baseline",
            "Transições aprendidas do POP909 preveem progressões reais melhor que os pesos "
            "heurísticos de FUNCTIONAL_MARKOV.",
            {"split_seed": SPLIT_SEED, "eval_order": EVAL_ORDER, "dataset_sha256": DATASET_SHA256},
            report)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"\nrelatório: {out}\nmodelo: {MODEL_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
