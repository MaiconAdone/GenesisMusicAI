"""Teste A/B cego: ritmo por células fixas × Genesis Rhythm v2 (mesma seed e parâmetros).

Para cada seed grava `par_<n>/A.mp3` e `B.mp3` com ordem sorteada (random.Random(seed)) e registra
as duas composições na memória. A correspondência fica em `chave.json` — ouça e avalie ANTES de
abri-la:

  .venv\\Scripts\\python.exe scripts\\ab_rhythm.py --seeds 1,2,3
  .venv\\Scripts\\python.exe scripts\\memory.py rate <id> --overall 4 --rhythm 5 ...
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.memory.store import DEFAULT_DB, GenesisMemory
from engines.composer.composer import CompositionParams, compose
from engines.critic.metrics import evaluate
from engines.synthesis.render import export_audio, to_midi


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seeds", default="1,2,3")
    ap.add_argument("--key", default="C")
    ap.add_argument("--scale", default="major")
    ap.add_argument("--bpm", type=float, default=100)
    ap.add_argument("--out", type=Path, default=ROOT / "outputs" / "ab" / "rhythm_v2")
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = ap.parse_args()
    mem = GenesisMemory(args.db)
    key = {}
    for n, seed in enumerate(int(s) for s in args.seeds.split(",")):
        variants = {}
        for model in ("cells", "neural"):
            g = compose(CompositionParams(title=f"AB ritmo seed {seed}", key=args.key,
                                          scale=args.scale, bpm=args.bpm, seed=seed,
                                          rhythm_model=model))
            g.metrics = evaluate(g)
            variants[model] = g
        order = ["cells", "neural"]
        random.Random(seed).shuffle(order)
        d = args.out / f"par_{n + 1}"
        d.mkdir(parents=True, exist_ok=True)
        for label, model in zip("AB", order, strict=True):
            g = variants[model]
            export_audio(g, d / label, ["mp3"])
            to_midi(g, d / f"{label}.mid")
            cid = mem.record_composition(g, {"mp3": str(d / f"{label}.mp3")})
            key[f"par_{n + 1}/{label}"] = {"id": cid, "rhythm_model": model, "seed": seed}
        print(f"par_{n + 1}: A={key[f'par_{n + 1}/A']['id']}  B={key[f'par_{n + 1}/B']['id']}")
    (args.out / "chave.json").write_text(json.dumps(key, indent=2, ensure_ascii=False),
                                         encoding="utf-8")
    print(f"\nouça {args.out}; avalie com scripts/memory.py rate <id>; só depois abra chave.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
