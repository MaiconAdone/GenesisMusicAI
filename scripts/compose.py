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

from core.brain.brain import BrainConfig, GenesisBrain
from core.memory.store import DEFAULT_DB, GenesisMemory
from core.reasoning.nl_parser import parse
from engines.composer.composer import COMPOSER_VERSION, CompositionParams, compose
from engines.critic.metrics import evaluate
from engines.notation.musicxml import read_musicxml, spelled_progression, to_musicxml
from engines.synthesis.render import AUDIO_FORMATS, export_audio, read_midi_notes, to_json, to_midi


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
    ap.add_argument("--no-wav", action="store_true", help="nao renderiza audio")
    ap.add_argument("--formats", default="wav,flac,mp3,musicxml",
                    help="lista: wav, flac, mp3, ogg, musicxml (MIDI e JSON sempre)")
    ap.add_argument("--stems", action="store_true", help="grava um WAV por faixa em stems/")
    ap.add_argument("--no-memory", action="store_true", help="nao registra na memoria SQLite")
    ap.add_argument("--db", default=str(DEFAULT_DB), help="banco SQLite da memoria")
    ap.add_argument("--prompt", help="pedido em linguagem natural (substitui key/scale/bpm/title)")
    ap.add_argument("--harmony-model", default="heuristic", choices=["heuristic", "pop909"],
                    help="transicoes de graus: pesos heuristicos ou Markov aprendido do POP909")
    ap.add_argument("--rhythm-model", default="cells", choices=["cells", "neural"],
                    help="ritmo dos motivos: celulas fixas ou Genesis Rhythm v2 (requer PyTorch)")
    ap.add_argument("--brain", action="store_true",
                    help="Genesis Brain: gera candidatos, avalia com o critico e escolhe o melhor")
    ap.add_argument("--candidates", type=int, default=4, help="candidatos por rodada (--brain)")
    ap.add_argument("--rounds", type=int, default=3, help="rodadas maximas (--brain)")
    ap.add_argument("--time-budget", type=float, default=60.0, help="segundos (--brain)")
    ap.add_argument("--repair", action="store_true",
                    help="reparo local do melhor candidato a cada rodada (--brain)")
    a = ap.parse_args()

    tracemalloc.start()
    t0 = time.perf_counter()
    request = None
    if a.prompt:
        request = parse(a.prompt, default_seed=a.seed)
        params = request.params
    else:
        params = CompositionParams(title=a.title, key=a.key, scale=a.scale, bpm=a.bpm, seed=a.seed)
    params.harmony_model = a.harmony_model
    params.rhythm_model = a.rhythm_model
    brain_report = None
    if a.brain:
        cfg = BrainConfig(candidates_per_round=a.candidates, max_rounds=a.rounds,
                          time_budget_s=a.time_budget, repair=a.repair)
        mem = None if a.no_memory else GenesisMemory(a.db)  # preferências humanas, se houver
        fix = tuple(k for k, default in (("harmony_model", "heuristic"), ("rhythm_model", "cells"))
                    if getattr(params, k) != default)  # flag explícita = escolha do usuário
        result = GenesisBrain(cfg, memory=mem).run(params, fix=fix)
        g, brain_report = result.best.gmr, result.report()
        params = result.best.params
        print(f"brain: {len(result.candidates)} candidatos, escolhido #{result.best.index} "
              f"(objetivo {result.best.score.objective}, parada: {result.stop_reason})")
    else:
        g = compose(params)
    t_compose = time.perf_counter() - t0
    g.metrics = evaluate(g)
    if request:
        g.constraints["request"] = {
            "text": request.text, "parser_version": request.parser_version,
            "recognized": request.recognized, "unsupported": request.unsupported,
            "target_duration_s": request.target_duration_s,
            "actual_duration_s": round(request.actual_duration_s, 2),
        }

    slug = f"{params.key}_{params.scale}_seed{params.seed}".replace("#", "s")
    if params.harmony_model != "heuristic":
        slug += f"_{params.harmony_model}"
    if params.rhythm_model != "cells":
        slug += f"_rhythm-{params.rhythm_model}"
    if a.brain:
        slug += "_brain"
    if request:
        slug = "prompt_" + slug
    out = Path(a.out) / slug
    previous = out / f"{slug}.gmr.json"
    if previous.is_file() and json.loads(previous.read_text(encoding="utf-8")).get("id") != g.id:
        # a pasta pertence a outra composicao (ex.: mesmo tom/seed com outro pedido): nao sobrescrever
        slug = f"{slug}_{g.id}"
        out = Path(a.out) / slug
    out.mkdir(parents=True, exist_ok=True)
    midi = to_midi(g, out / f"{slug}.mid")
    roundtrip = read_midi_notes(midi)
    expected = sum(len(t.notes) for t in g.tracks)
    g.metrics["midi_roundtrip"] = {"expected_notes": expected, "read_notes": len(roundtrip),
                                   "valid": len(roundtrip) == expected}
    formats = [f.strip().lower() for f in a.formats.split(",") if f.strip()]
    if a.no_wav:
        formats = [f for f in formats if f not in AUDIO_FORMATS]
    files = [midi]
    if "musicxml" in formats:
        xml_path = out / f"{slug}.musicxml"
        to_musicxml(g, xml_path)
        score = read_musicxml(xml_path)
        bad_measures = sum(d != 48 for durs in score["measure_durations"].values() for d in durs)
        n_xml = sum(len(v) for v in score["notes"].values())
        g.metrics["musicxml"] = {"parts": len(score["parts"]), "notes": n_xml,
                                 "measures_with_wrong_duration": bad_measures,
                                 "valid": bad_measures == 0 and len(score["parts"]) == len(g.tracks)}
        files.append(xml_path)
    audio = None
    t1 = time.perf_counter()
    audio_fmts = [f for f in formats if f in AUDIO_FORMATS]
    if audio_fmts:
        audio = export_audio(g, out / slug, audio_fmts,
                             stems_dir=(out / "stems") if a.stems else None)
        files += [out / f"{slug}.{f}" for f in audio_fmts]
    t_render = time.perf_counter() - t1
    gmr_path = to_json(g, out / f"{slug}.gmr.json")
    files.append(gmr_path)
    _, peak_mem = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    manifest = {
        "id": g.id, "title": g.title, "seed": g.seed, "composer_version": COMPOSER_VERSION,
        "gmr_version": g.gmr_version, "key": g.key_name, "bpm": g.bpm,
        "bars": sum(s.bars for s in g.sections), "form": [s.name for s in g.sections],
        "progression": spelled_progression(g),
        "tracks": {t.name: {"role": t.role, "program": t.program, "notes": len(t.notes)} for t in g.tracks},
        "request": g.constraints.get("request"),
        "audio": audio, "metrics": g.metrics, "brain": brain_report,
        "resources": {"compose_s": round(t_compose, 4), "render_s": round(t_render, 3),
                      "python_peak_alloc_mb": round(peak_mem / 2**20, 2), "gpu_used": False,
                      "python": platform.python_version()},
        "files": {f.name: {"bytes": f.stat().st_size, "sha256": sha256(f)} for f in files},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("id", "key", "bars", "tracks", "request", "audio",
                                               "resources")}, indent=2, ensure_ascii=False))
    print("output:", out)
    if not a.no_memory:
        mem = GenesisMemory(a.db)
        files_map = {f.name: str(f) for f in files} | {"manifest.json": str(out / "manifest.json")}
        print("memoria:", mem.record_composition(g, files_map), "->", mem.path)
    return 0 if g.metrics["midi_roundtrip"]["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
