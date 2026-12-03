"""Genesis Rhythm v1 (Fase 4): Transformer pequeno × Markov no ritmo melódico do POP909.

Tokens: intervalo entre ataques em semicolcheias (1..16) por frase. Mesmo split por canção da v0.8
(seed 0). Todos os modelos avaliados nos mesmos tokens de teste (posição ≥ EVAL_FROM).

  .venv\\Scripts\\python.exe scripts\\train_rhythm.py [--configs small,base] [--epochs 40] [--no-memory]
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import torch

from core.data.pop909 import (
    DATASET_ID,
    DATASET_SHA256,
    DEFAULT_ROOT,
    load_song,
    song_ids,
    split_ids,
)
from core.hardware.device import select_device
from core.memory.store import DEFAULT_DB, GenesisMemory
from engines.neural import rhythm_model as rm
from engines.probabilistic.corpus_tokens import IOI_VOCAB, rhythm_sequences
from engines.probabilistic.markov import MarkovChain, cross_entropy, tune_alpha

SPLIT_SEED = 0
EVAL_FROM = 4  # Markov de ordem até 4 tem contexto completo a partir daqui
CONFIGS = {
    "small": rm.RhythmConfig(d_model=128, n_layers=2, n_heads=4, d_ff=512),
    "base": rm.RhythmConfig(),  # ~4,8M parâmetros
}
CKPT_DIR = ROOT / "checkpoints" / "rhythm"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--configs", default="small,base")
    ap.add_argument("--epochs", type=int, default=40)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--no-memory", action="store_true")
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = ap.parse_args()
    device = select_device()
    split = split_ids(song_ids(), seed=SPLIT_SEED)
    data = {part: [s for i in ids for s in rhythm_sequences(load_song(DEFAULT_ROOT / i))]
            for part, ids in split.items()}
    tr, va, te = data["train"], data["valid"], data["test"]
    report: dict = {
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"), "dataset": DATASET_ID,
        "dataset_sha256": DATASET_SHA256, "split_seed": SPLIT_SEED, "eval_from": EVAL_FROM,
        "token": "IOI em semicolcheias 1..16", "device": device, "torch": torch.__version__,
        "tokens": {k: sum(map(len, v)) for k, v in data.items()},
        "phrases": {k: len(v) for k, v in data.items()}, "metric": "bits/token no teste",
        "models": {}}
    report["models"]["uniform"] = {"bits": math.log2(len(IOI_VOCAB))}
    for order in range(5):
        alpha, _ = tune_alpha(order, IOI_VOCAB, tr, va, eval_order=EVAL_FROM)
        m = MarkovChain(order, IOI_VOCAB, alpha).fit(tr)
        h, n = cross_entropy(m.prob, te, EVAL_FROM)
        report["models"][f"markov{order}"] = {"alpha": alpha, "bits": round(h, 4), "params": None}
        report["n_test_tokens"] = n
        print(f"markov ordem {order}: {h:.4f} bits (α={alpha})")
    for name in args.configs.split(","):
        cfg = CONFIGS[name]
        torch.manual_seed(args.seed)
        model = rm.RhythmTransformer(cfg)
        print(f"\n{name}: {rm.n_params(model):,} parâmetros")
        res = rm.train(model, tr, va, device, seed=args.seed, epochs=args.epochs,
                       valid_from=EVAL_FROM)
        t0 = time.perf_counter()
        h, n = rm.evaluate_bits(model, te, device, EVAL_FROM)
        assert n == report["n_test_tokens"]
        ck = CKPT_DIR / f"genesis_rhythm_v{rm.MODEL_VERSION}_{name}.pt"
        rm.save(model, ck, {"dataset_sha256": DATASET_SHA256, "split_seed": SPLIT_SEED,
                            "seed": args.seed, "test_bits": round(h, 4)})
        report["models"][f"transformer_{name}"] = {
            "bits": round(h, 4), "params": rm.n_params(model), "config": asdict(cfg),
            "best_epoch": res.best_epoch, "epochs_run": res.epochs_run,
            "valid_bits": res.best_valid_bits, "train_seconds": res.seconds,
            "eval_seconds": round(time.perf_counter() - t0, 1), "peak_vram_mib": res.peak_vram_mib,
            "checkpoint": str(ck.relative_to(ROOT)), "history": res.history}
        print(f"{name}: teste {h:.4f} bits")
    for v in report["models"].values():
        v["perplexity"] = round(2 ** v["bits"], 4)
    # Bootstrap pareado por frase: Δ = bits(Markov 4) − bits(Transformer); IC 95%, 2000 reamostras
    m4 = MarkovChain(4, IOI_VOCAB, report["models"]["markov4"]["alpha"]).fit(tr)
    ref = [[-math.log2(m4.prob(s[:i], s[i])) for i in range(EVAL_FROM, len(s))] for s in te]
    for name in args.configs.split(","):
        model, _ = rm.load(CKPT_DIR / f"genesis_rhythm_v{rm.MODEL_VERSION}_{name}.pt", device)
        nn_bits = [[-x for x in rm.sequence_log2probs(model, s, device)[EVAL_FROM:]] for s in te]
        pairs = [(sum(a) - sum(b), len(a)) for a, b in zip(ref, nn_bits, strict=True) if a]
        rng = random.Random(0)
        deltas = []
        for _ in range(2000):
            smp = [pairs[rng.randrange(len(pairs))] for _ in pairs]
            deltas.append(sum(d for d, _ in smp) / sum(n for _, n in smp))
        deltas.sort()
        report["models"][f"transformer_{name}"]["delta_vs_markov4"] = {
            "bits": round(sum(d for d, _ in pairs) / sum(n for _, n in pairs), 4),
            "ci95": [round(deltas[49], 4), round(deltas[1949], 4)], "resamples": 2000,
            "unit": "frase (pareado)"}
    out = ROOT / "outputs" / "experiments" / "rhythm_v1" / "report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    if not args.no_memory:
        GenesisMemory(args.db).record_experiment(
            "genesis_rhythm_v1",
            "Um Transformer pequeno prevê o ritmo melódico do POP909 melhor que Markov de ordem ≤ 4.",
            {"configs": args.configs, "epochs": args.epochs, "seed": args.seed,
             "eval_from": EVAL_FROM}, report)
    print("\n" + "\n".join(f"{k:22s} {v['bits']:.4f} bits  ppl {v['perplexity']:.3f}"
                           for k, v in report["models"].items()))
    print(f"relatório: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
