"""CLI da memoria (SQLite): listar, consultar, avaliar composicoes e ver preferencias agregadas.

Exemplos:
  .venv\\Scripts\\python.exe scripts\\memory.py list
  .venv\\Scripts\\python.exe scripts\\memory.py show d170ee4c
  .venv\\Scripts\\python.exe scripts\\memory.py rate d170ee4c --overall 4 --melody 3 --decision approved --comment "bom climax"
  .venv\\Scripts\\python.exe scripts\\memory.py prefs
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.memory.store import CRITERIA, DECISIONS, DEFAULT_DB, GenesisMemory


def _print(obj) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False, default=str))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Memoria do Genesis Music AI")
    ap.add_argument("--db", default=str(DEFAULT_DB))
    sub = ap.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list")
    ls.add_argument("--key")
    ls.add_argument("--scale")
    ls.add_argument("--min-rating", type=float)
    ls.add_argument("--limit", type=int, default=50)
    sh = sub.add_parser("show")
    sh.add_argument("id", help="id ou prefixo unico")
    rt = sub.add_parser("rate")
    rt.add_argument("id")
    for c in CRITERIA:
        rt.add_argument(f"--{c}", type=int, required=(c == "overall"), choices=range(1, 6))
    rt.add_argument("--decision", choices=DECISIONS, default="neutral")
    rt.add_argument("--comment")
    rt.add_argument("--tags", default="", help="separadas por virgula")
    rt.add_argument("--evaluator", default="user")
    sub.add_parser("prefs")
    sub.add_parser("stats")
    sub.add_parser("experiments")
    a = ap.parse_args(argv)

    mem = GenesisMemory(a.db)
    if a.cmd == "list":
        _print(mem.list_compositions(a.key, a.scale, a.min_rating, a.limit))
    elif a.cmd == "show":
        comp = mem.get_composition(a.id)
        if comp is None:
            print(f"nao encontrada (ou prefixo ambiguo): {a.id}", file=sys.stderr)
            return 1
        comp.pop("metrics", None)
        comp["evaluations"] = mem.evaluations_for(comp["id"])
        _print(comp)
    elif a.cmd == "rate":
        scores = {c: getattr(a, c) for c in CRITERIA if c != "overall"}
        try:
            eid = mem.add_evaluation(a.id, a.overall, evaluator=a.evaluator, decision=a.decision,
                                     comment=a.comment, tags=[t for t in a.tags.split(",") if t],
                                     **scores)
        except (KeyError, ValueError) as exc:
            print(exc, file=sys.stderr)
            return 1
        print(f"avaliacao {eid} registrada")
    elif a.cmd == "prefs":
        _print(mem.preference_summary())
    elif a.cmd == "stats":
        _print(mem.stats())
    elif a.cmd == "experiments":
        _print(mem.list_experiments())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
