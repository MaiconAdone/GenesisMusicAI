"""CLI: gera uma composicao, exporta MIDI/WAV/JSON e manifesto com metricas e recursos.

Uso:  .venv\\Scripts\\python.exe scripts\\compose.py --key D --scale minor --bpm 96 --seed 42
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engines.composer.composer import COMPOSER_VERSION, CompositionParams, compose
from engines.critic.metrics import evaluate
from engines.synthesis.render import read_midi_notes, to_json, to_midi, to_wav


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", default="Genesis Study No. 1")
    ap.add_argument("--key", default="D")
    ap.add_argument("--scale", default="minor")
    ap.add_argument("--bpm", type=float, default=96)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(ROOT / "outputs" / "compositions"))
    ap.add_argument("--no-wav", action="store_true")
    a = ap.parse_args()

    tracemalloc.start()
    t0 = time.perf_counter()
    g = compose(CompositionParams(title=a.title, key=a.key, scale=a.scale, bpm=a.bpm, seed=a.seed))
    t_compose = time.perf_counter() - t0
    g.metrics = evaluate(g)

    slug = f"{a.key}_{a.scale}_seed{a.seed}".replace("#", "s")
    out = Path(a.out) / slug
    out.mkdir(parents=True, exist_ok=True)
    midi = to_midi(g, out / f"{slug}.mid")
    roundtrip = read_midi_notes(midi)
    expected = sum(len(t.notes) for t in g.tracks)
    g.metrics["midi_roundtrip"] = {"expected_notes": expected, "read_notes": len(roundtrip),
                                   "valid": len(roundtrip) == expected}
    audio = None
    t1 = time.perf_counter()
    if not a.no_wav:
        audio = to_wav(g, out / f"{slug}.wav")
    t_render = time.perf_counter() - t1
    gmr_path = to_json(g, out / f"{slug}.gmr.json")
    _, peak_mem = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    files = [midi, gmr_path] + ([out / f"{slug}.wav"] if audio else [])
    manifest = {
        "id": g.id, "title": g.title, "seed": g.seed, "composer_version": COMPOSER_VERSION,
        "gmr_version": g.gmr_version, "key": g.key_name, "bpm": g.bpm,
        "bars": sum(s.bars for s in g.sections), "form": [s.name for s in g.sections],
        "progression": [c.symbol for c in g.chords],
        "audio": audio, "metrics": g.metrics,
        "resources": {"compose_s": round(t_compose, 4), "render_s": round(t_render, 3),
                      "python_peak_alloc_mb": round(peak_mem / 2**20, 2), "gpu_used": False,
                      "python": platform.python_version()},
        "files": {f.name: {"bytes": f.stat().st_size, "sha256": sha256(f)} for f in files},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("id", "key", "bars", "audio", "resources")}, indent=2))
    print("output:", out)
    return 0 if g.metrics["midi_roundtrip"]["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
