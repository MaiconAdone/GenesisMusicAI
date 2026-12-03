"""Genesis Rhythm (Fase 4): Transformers × Markov no ritmo melódico do POP909.

Tokens: intervalo entre ataques (IOI) em semicolcheias (1..16) por frase. v2 condiciona em posição
métrica e distância até a próxima troca de acorde. Mesmo split por canção (seed 0). Todos os
modelos avaliados nos mesmos tokens de teste (posição ≥ EVAL_FROM); bootstrap pareado por frase.

  .venv\\Scripts\\python.exe scripts\\train_rhythm.py [--configs small,small_cond,base_cond]
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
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
from engines.probabilistic.corpus_tokens import IOI_VOCAB, rhythm_phrases
from engines.probabilistic.markov import ContextMarkov

SPLIT_SEED = 0
EVAL_FROM = 4
ALPHAS = (0.01, 0.03, 0.1, 0.3, 1.0, 3.0)
CONFIGS = {
    "small": rm.RhythmConfig(d_model=128, n_layers=2, n_heads=4, d_ff=512),
    "base": rm.RhythmConfig(),
    "small_cond": rm.RhythmConfig(d_model=128, n_layers=2, n_heads=4, d_ff=512, conditioned=True),
    "base_cond": rm.RhythmConfig(conditioned=True),
}
CKPT_DIR = ROOT / "checkpoints" / "rhythm"


def ckpt_path(name: str) -> Path:
    return CKPT_DIR / f"genesis_rhythm_v{rm.MODEL_VERSION}_{name}.pt"


def markov_key(order: int, cond: str):
    """cond: '' (só IOIs), 'pos', 'pos+chord'."""
    def key(it, i):
        k = (tuple(it.iois[max(0, i - order):i]),)
        if "pos" in cond:
            k += (it.pos[i],)
        if "chord" in cond:
            k += (it.chord_dist[i],)
        return k
    return key


def per_token_bits(name, model_or_markov, te, device) -> list[list[float]]:
    if isinstance(model_or_markov, ContextMarkov):
        return [[-math.log2(model_or_markov.prob_at(s, i)) for i in range(EVAL_FROM, len(s.iois))]
                for s in te]
    return [[-x for x in rm.sequence_log2probs(model_or_markov, s, device)[EVAL_FROM:]] for s in te]


def paired_bootstrap(a: list[list[float]], b: list[list[float]], n: int = 2000) -> dict:
    """Δ = bits(a) − bits(b) por token, reamostrando frases; IC 95%."""
    pairs = [(sum(x) - sum(y), len(x)) for x, y in zip(a, b, strict=True) if x]
    rng = random.Random(0)
    ds = []
    for _ in range(n):
        smp = [pairs[rng.randrange(len(pairs))] for _ in pairs]
        ds.append(sum(d for d, _ in smp) / sum(k for _, k in smp))
    ds.sort()
    return {"bits": round(sum(d for d, _ in pairs) / sum(k for _, k in pairs), 4),
            "ci95": [round(ds[int(0.025 * n)], 4), round(ds[int(0.975 * n) - 1], 4)],
            "resamples": n}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--configs", default="small,small_cond,base_cond")
    ap.add_argument("--epochs", type=int, default=40)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--no-memory", action="store_true")
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = ap.parse_args()
    device = select_device()
    split = split_ids(song_ids(), seed=SPLIT_SEED)
    data = {part: [p for i in ids for p in rhythm_phrases(load_song(DEFAULT_ROOT / i))]
            for part, ids in split.items()}
    tr, va, te = data["train"], data["valid"], data["test"]
    report: dict = {
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"), "dataset": DATASET_ID,
        "dataset_sha256": DATASET_SHA256, "split_seed": SPLIT_SEED, "eval_from": EVAL_FROM,
        "token": "IOI em semicolcheias 1..16; condições: posição métrica 0..15, semicolcheias até "
                 "a próxima troca de acorde 0..16", "device": device, "torch": torch.__version__,
        "tokens": {k: sum(len(p.iois) for p in v) for k, v in data.items()},
        "phrases": {k: len(v) for k, v in data.items()}, "metric": "bits/token no teste",
        "models": {"uniform": {"bits": math.log2(len(IOI_VOCAB))}}}
    bits: dict[str, list[list[float]]] = {}
    for cond in ("", "pos", "pos+chord"):
        for order in (1, 2, 3, 4):
            def fit(a, order=order, cond=cond):
                return ContextMarkov(markov_key(order, cond), IOI_VOCAB, a,
                                     target=lambda s: s.iois).fit(tr)
            alpha = min(ALPHAS, key=lambda a: fit(a).cross_entropy(va, EVAL_FROM)[0])
            m = fit(alpha)
            h, n = m.cross_entropy(te, EVAL_FROM)
            name = f"markov{order}" + (f"+{cond}" if cond else "")
            report["models"][name] = {"alpha": alpha, "bits": round(h, 4)}
            report["n_test_tokens"] = n
            bits[name] = per_token_bits(name, m, te, device)
            print(f"{name:20s} {h:.4f} bits (α={alpha})")
    for name in args.configs.split(","):
        cfg = CONFIGS[name]
        torch.manual_seed(args.seed)
        model = rm.RhythmTransformer(cfg)
        print(f"\n{name}: {rm.n_params(model):,} parâmetros")
        res = rm.train(model, tr, va, device, seed=args.seed, epochs=args.epochs,
                       valid_from=EVAL_FROM)
        h, n = rm.evaluate_bits(model, te, device, EVAL_FROM)
        assert n == report["n_test_tokens"]
        rm.save(model, ckpt_path(name), {"dataset_sha256": DATASET_SHA256, "split_seed": SPLIT_SEED,
                                         "seed": args.seed, "test_bits": round(h, 4)})
        key = f"transformer_{name}"
        report["models"][key] = {
            "bits": round(h, 4), "params": rm.n_params(model), "config": asdict(cfg),
            "best_epoch": res.best_epoch, "epochs_run": res.epochs_run,
            "valid_bits": res.best_valid_bits, "train_seconds": res.seconds,
            "peak_vram_mib": res.peak_vram_mib,
            "checkpoint": str(ckpt_path(name).relative_to(ROOT)), "history": res.history}
        bits[key] = per_token_bits(key, model, te, device)
        print(f"{name}: teste {h:.4f} bits")
    for v in report["models"].values():
        v["perplexity"] = round(2 ** v["bits"], 4)
    markovs = [k for k in report["models"] if k.startswith("markov")]
    best_m = min(markovs, key=lambda k: report["models"][k]["bits"])
    best_plain = min((k for k in markovs if "+" not in k), key=lambda k: report["models"][k]["bits"])
    comps = {}
    for k, kb in bits.items():
        if k.startswith("transformer"):
            comps[f"{best_plain} − {k}"] = paired_bootstrap(bits[best_plain], kb)
            comps[f"{best_m} − {k}"] = paired_bootstrap(bits[best_m], kb)
    if "transformer_small" in bits and "transformer_small_cond" in bits:
        comps["transformer_small − transformer_small_cond"] = paired_bootstrap(
            bits["transformer_small"], bits["transformer_small_cond"])
    report["comparisons"] = comps
    out = ROOT / "outputs" / "experiments" / "rhythm_v2" / "report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    if not args.no_memory:
        GenesisMemory(args.db).record_experiment(
            "genesis_rhythm_v2",
            "Condicionar o ritmo em posição métrica e troca de acorde reduz a entropia do próximo "
            "IOI, e o Transformer condicionado supera o melhor Markov condicionado.",
            {"configs": args.configs, "epochs": args.epochs, "seed": args.seed,
             "eval_from": EVAL_FROM}, report)
    print("\n" + "\n".join(f"{k:32s} {v['bits']:.4f} bits  ppl {v['perplexity']:.3f}"
                           for k, v in report["models"].items()))
    print("\n" + "\n".join(f"Δ {k}: {v['bits']} IC95 {v['ci95']}" for k, v in comps.items()))
    print(f"relatório: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
