"""Mede o Genesis Brain × geração única no objetivo declarado do Crítico.

Para cada pedido (tonalidade × seed): a geração única é o candidato 0 (seed do pedido, modelos
padrão); o Brain escolhe entre os candidatos. Como o Brain seleciona pelo mesmo objetivo medido, o
ganho é esperado por construção — o que interessa é QUANTO, a que custo, e se a escolha muda as
características musicais (variância, modelos escolhidos). Sem memória (preferências = 0).

  .venv\\Scripts\\python.exe scripts\\brain_bench.py [--seeds 10] [--candidates 4] [--rounds 2]
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.brain.brain import BrainConfig, GenesisBrain
from engines.composer.composer import CompositionParams

KEYS = (("C", "major"), ("A", "minor"), ("D", "dorian"), ("E", "minor"), ("G", "mixolydian"))


def bootstrap_ci(xs: list[float], n: int = 2000) -> list[float]:
    rng = random.Random(0)
    means = sorted(statistics.fmean(rng.choices(xs, k=len(xs))) for _ in range(n))
    return [round(means[int(0.025 * n)], 4), round(means[int(0.975 * n) - 1], 4)]


def repair_suite(seeds: int) -> int:
    """Mesmo orçamento de avaliações: 4 gerados + 1 reparo  ×  5 gerados (só seeds, 1 rodada)."""
    rep_cfg = BrainConfig(candidates_per_round=4, max_rounds=1, time_budget_s=600,
                          target_objective=2.0, explore_models=False, repair=True)
    gen_cfg = BrainConfig(candidates_per_round=5, max_rounds=1, time_budget_s=600,
                          target_objective=2.0, explore_models=False)
    diffs, chose_repair, changes, gain_on_src = [], 0, [], []
    for key, scale in KEYS:
        for s in range(seeds):
            p = CompositionParams(key=key, scale=scale, seed=s, drums=False)
            a, b = GenesisBrain(rep_cfg).run(p), GenesisBrain(gen_cfg).run(p)
            diffs.append(a.best.score.objective - b.best.score.objective)
            rep = [c for c in a.candidates if c.origin.startswith("repair")]
            if rep:
                src = a.candidates[int(rep[0].origin.split(":")[1])]
                gain_on_src.append(rep[0].score.objective - src.score.objective)
                changes.append(rep[0].repair["changes"])
            chose_repair += a.best.origin.startswith("repair")
    res = {"requests": len(diffs), "budget": "5 avaliações por pedido",
           "repair_minus_regenerate_mean": round(statistics.fmean(diffs), 4),
           "ci95": bootstrap_ci(diffs),
           "repair_chosen_fraction": round(chose_repair / len(diffs), 3),
           "repair_gain_over_source_mean": round(statistics.fmean(gain_on_src), 4),
           "repair_gain_over_source_ci95": bootstrap_ci(gain_on_src),
           "repair_changes_mean": round(statistics.fmean(changes), 2)}
    print(json.dumps(res, indent=2, ensure_ascii=False))
    out = ROOT / "outputs" / "experiments" / "brain_v0_2" / "repair_vs_regenerate.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print("relatório:", out)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seeds", type=int, default=10)
    ap.add_argument("--candidates", type=int, default=4)
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--suite", default="selection", choices=["selection", "repair"])
    args = ap.parse_args()
    if args.suite == "repair":
        return repair_suite(args.seeds)
    report: dict = {"keys": [f"{k} {s}" for k, s in KEYS], "seeds": args.seeds, "modes": {}}
    for mode, explore in (("seeds_only", False), ("seeds+models", True)):
        cfg = BrainConfig(candidates_per_round=args.candidates, max_rounds=args.rounds,
                          time_budget_s=600, target_objective=2.0, explore_models=explore)
        gains, single, chosen, secs, fails0, picks = [], [], [], [], 0, Counter()
        for key, scale in KEYS:
            for s in range(args.seeds):
                t = time.perf_counter()
                r = GenesisBrain(cfg).run(CompositionParams(key=key, scale=scale, seed=s,
                                                            drums=False))
                secs.append(time.perf_counter() - t)
                c0 = r.candidates[0].score
                fails0 += not c0.passes_constraints
                single.append(c0.objective)
                chosen.append(r.best.score.objective)
                gains.append(r.best.score.objective - c0.objective)
                picks[(r.best.params.harmony_model, r.best.params.rhythm_model)] += 1
        report["modes"][mode] = {
            "requests": len(gains), "candidates_per_request": args.candidates * args.rounds,
            "single_objective_mean": round(statistics.fmean(single), 4),
            "brain_objective_mean": round(statistics.fmean(chosen), 4),
            "gain_mean": round(statistics.fmean(gains), 4), "gain_ci95": bootstrap_ci(gains),
            "gain_zero_fraction": round(sum(g == 0 for g in gains) / len(gains), 3),
            "single_fails_constraints": fails0,
            "seconds_per_request_mean": round(statistics.fmean(secs), 2),
            "chosen_models": {f"{h}/{r}": n for (h, r), n in picks.most_common()}}
        print(mode, json.dumps(report["modes"][mode], ensure_ascii=False))
    out = ROOT / "outputs" / "experiments" / "brain_v0_1" / "bench.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("relatório:", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
