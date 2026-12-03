"""Valida o Crítico contra as avaliações humanas da memória (Spearman, permutação, bootstrap).

  .venv\\Scripts\\python.exe scripts\\critic_validation.py [--target overall|rhythm|melody] [--min-n 20] [--tag ab_blind]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.memory.store import CRITERIA, DEFAULT_DB, GenesisMemory
from engines.critic.validation import validate


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--target", default="overall", choices=CRITERIA)
    ap.add_argument("--min-n", type=int, default=20)
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--record", action="store_true", help="registra como experimento na memória")
    ap.add_argument("--tag", default=None,
                    help="só avaliações com esta etiqueta (ex.: ab_blind = A/B cegas do Studio)")
    args = ap.parse_args()
    mem = GenesisMemory(args.db)
    res = validate(mem.rated(tag=args.tag), target=args.target, min_n=args.min_n)
    res["tag"] = args.tag
    print(json.dumps(res, indent=2, ensure_ascii=False))
    if res["status"] != "ok":
        print(f"\nAVISO: {res['n']} avaliações (< {args.min_n}); não ajuste pesos com base nisto.")
    if args.record:
        mem.record_experiment("critic_validation",
                              "O objetivo do Crítico correlaciona positivamente com a nota humana.",
                              {"target": args.target, "min_n": args.min_n, "tag": args.tag}, res)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
