"""Genesis Studio API (FastAPI): compor, abrir, ouvir e avaliar composições — tudo local.

  .venv\\Scripts\\python.exe -m uvicorn api.server:app --port 8765
  (ou scripts\\studio.ps1, que também compila a interface em studio/dist)

Composições da memória são reabertas pelo GMR salvo ou regeneradas deterministicamente a partir
dos parâmetros gravados; a regeneração é conferida pelo id e pela impressão digital do conteúdo.
"""

from __future__ import annotations

import os
import time
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from core.brain.brain import BRAIN_VERSION, BrainConfig, GenesisBrain
from core.brain.resources import detect
from core.evaluation import blind_ab
from core.gmr.schema import GMR
from core.memory.store import CRITERIA, DECISIONS, DEFAULT_DB, GenesisMemory, recorded_fingerprint
from core.reasoning.nl_parser import asks_for_drums, parse
from engines.arrangement.instruments import CATALOG, ENSEMBLES
from engines.composer.composer import (
    CompositionParams,
    compose,
    legacy_composition_id,
    params_from_dict,
)
from engines.critic.metrics import evaluate
from engines.critic.score import score as critic_score
from engines.notation.musicxml import spelled_progression
from engines.synthesis.render import export_audio

API_VERSION = "0.2.0"
ENSEMBLE_LABELS = {"string_quartet": "Quarteto de cordas", "piano_trio": "Trio com piano",
                   "wind_quintet": "Quinteto de sopros", "brass_quintet": "Quinteto de metais",
                   "chamber_orchestra": "Orquestra de câmara"}
ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "studio" / "dist"


class ComposeRequest(BaseModel):
    prompt: str | None = Field(None, max_length=2000)
    key: str = "C"
    scale: str = "major"
    bpm: float = Field(100, ge=30, le=240)
    seed: int = Field(42, ge=0)
    harmony_model: str = "heuristic"
    rhythm_model: str = "cells"
    brain: bool = False
    candidates: int = Field(4, ge=1, le=16)
    rounds: int = Field(2, ge=1, le=5)
    repair: bool = False
    # formacao pronta (chave de ENSEMBLES); vale tambem sobre o pedido em texto. None = sem arranjo
    # (ou o que o texto pedir)
    ensemble: str | None = None


class EvaluationRequest(BaseModel):
    overall: int = Field(ge=1, le=5)
    melody: int | None = Field(None, ge=1, le=5)
    harmony: int | None = Field(None, ge=1, le=5)
    rhythm: int | None = Field(None, ge=1, le=5)
    form: int | None = Field(None, ge=1, le=5)
    originality: int | None = Field(None, ge=1, le=5)
    decision: str = "neutral"
    comment: str | None = Field(None, max_length=2000)
    tags: list[str] = []
    evaluator: str = "user"


class Scores(BaseModel):
    overall: int = Field(ge=1, le=5)
    melody: int | None = Field(None, ge=1, le=5)
    harmony: int | None = Field(None, ge=1, le=5)
    rhythm: int | None = Field(None, ge=1, le=5)
    form: int | None = Field(None, ge=1, le=5)
    originality: int | None = Field(None, ge=1, le=5)

    def scores(self) -> dict:
        return {k: v for k, v in self.model_dump().items() if v is not None}


class ABSessionRequest(BaseModel):
    factor: str = "rhythm_model"
    n_pairs: int = Field(10, ge=1, le=30)
    seed: int = Field(ge=0)
    bpm: float = Field(100, ge=30, le=240)


class ABRatingRequest(BaseModel):
    A: Scores
    B: Scores
    preference: str = Field(pattern="^(A|B|none)$")
    comment: str | None = Field(None, max_length=2000)


def gmr_view(g: GMR) -> dict:
    """Tudo o que o piano roll precisa, sem métricas volumosas."""
    return {
        "id": g.id, "title": g.title, "key": g.key_name, "scale": g.scale, "bpm": g.bpm,
        "time_signature": list(g.time_signature),
        "beats": max((n.start + n.duration for t in g.tracks for n in t.notes), default=0.0),
        "sections": [s.model_dump() for s in g.sections],
        "key_regions": [r.model_dump() for r in g.key_regions],
        "chords": [{"start": c.start, "duration": c.duration, "symbol": c.symbol,
                    "function": c.function} for c in g.chords],
        "progression": spelled_progression(g),
        "tracks": [{"name": t.name, "role": t.role, "program": t.program, "is_drum": t.is_drum,
                    "notes": [[n.pitch, n.start, n.duration, n.velocity] for n in t.notes]}
                   for t in g.tracks],
    }


def create_app(db_path: Path = DEFAULT_DB, out_dir: Path = ROOT / "outputs" / "studio",
               serve_ui: bool = True) -> FastAPI:
    app = FastAPI(title="Genesis Studio API", version=API_VERSION)
    mem = GenesisMemory(db_path)
    cache: dict[str, GMR] = {}

    def load_gmr(cid: str, blind_ok: bool = False) -> tuple[GMR, dict]:
        rec = mem.get_composition(cid)
        if rec is None:
            raise HTTPException(404, f"composição {cid!r} não encontrada")
        if not blind_ok and rec["id"] in mem.blinded_ids():
            raise HTTPException(403, "composição de uma sessão A/B cega em andamento")
        if rec["id"] in cache:
            return cache[rec["id"]], {"source": "cache", "verified": True}
        for path in rec["files"].values():
            if str(path).endswith(".gmr.json") and Path(path).is_file():
                g = GMR.model_validate_json(Path(path).read_text(encoding="utf-8"))
                if g.id != rec["id"]:  # pasta sobrescrita por outra composicao: regenerar
                    break
                if not g.metrics:
                    g.metrics = evaluate(g)
                cache[g.id] = g
                return g, {"source": "arquivo",
                           "verified": recorded_fingerprint(g, rec["params"]) == rec["gmr_sha256"]}
        try:
            p = params_from_dict(rec["params"])
            g = compose(p)
        except (ValueError, FileNotFoundError, RuntimeError) as exc:
            raise HTTPException(409, f"não foi possível regenerar: {exc}") from exc
        if g.id != rec["id"] and legacy_composition_id(p) == rec["id"]:
            g.id = rec["id"]  # registro anterior à v0.17.1 (id calculado pela fórmula antiga)
        if g.id != rec["id"]:
            raise HTTPException(409, "regeneração produziu outro id (ex.: candidato reparado); "
                                     "GMR original não está salvo")
        g.metrics = evaluate(g)
        verified = recorded_fingerprint(g, rec["params"]) == rec["gmr_sha256"]
        cache[g.id] = g
        return g, {"source": "regenerado", "verified": verified}

    def audio_path(g: GMR) -> Path:
        p = out_dir / g.id / f"{g.id}.mp3"
        if not p.is_file():
            p.parent.mkdir(parents=True, exist_ok=True)
            export_audio(g, p.with_suffix(""), ["mp3"])
        return p

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok", "api_version": API_VERSION, "brain_version": BRAIN_VERSION}

    @app.get("/api/resources")
    def resources() -> dict:
        r = detect()
        counts = {k: v for k, v in mem.stats().items() if k in ("compositions", "evaluations",
                                                                 "experiments")}
        return {"harmony_models": list(r.harmony_models), "rhythm_models": list(r.rhythm_models),
                "notes": list(r.notes), "memory": counts, "criteria": list(CRITERIA),
                "decisions": list(DECISIONS),
                "ensembles": [{"key": k, "label": ENSEMBLE_LABELS.get(k, k),
                               "instruments": [CATALOG[i].name for i in v]} for k, v in ENSEMBLES.items()]}

    @app.get("/api/compositions")
    def compositions(limit: int = 100) -> list[dict]:
        hidden = mem.blinded_ids()
        return [c for c in mem.list_compositions(limit=min(max(limit, 1), 500))
                if c["id"] not in hidden]

    @app.get("/api/compositions/{cid}")
    def composition(cid: str) -> dict:
        g, origin = load_gmr(cid)
        rec = mem.get_composition(cid)
        return {"record": {k: rec[k] for k in ("id", "title", "key_name", "scale", "bpm", "bars",
                                               "seed", "duration_s", "request_text", "features",
                                               "composer_version")},
                "origin": origin, "gmr": gmr_view(g), "critic": asdict(critic_score(g.metrics)),
                "evaluations": mem.evaluations_for(cid)}

    @app.get("/api/compositions/{cid}/audio")
    def audio(cid: str) -> FileResponse:
        g, _ = load_gmr(cid)
        return FileResponse(audio_path(g), media_type="audio/mpeg")

    @app.post("/api/compositions/{cid}/evaluations")
    def rate(cid: str, ev: EvaluationRequest) -> dict:
        rec = mem.get_composition(cid)
        if rec is None:
            raise HTTPException(404, f"composição {cid!r} não encontrada")
        if rec["id"] in mem.blinded_ids():
            raise HTTPException(403, "avalie pela sessão A/B cega")
        if ev.decision not in DECISIONS:
            raise HTTPException(422, f"decision deve ser um de {DECISIONS}")
        scores = {c: getattr(ev, c) for c in CRITERIA if c != "overall" and getattr(ev, c)}
        try:
            eid = mem.add_evaluation(cid, ev.overall, evaluator=ev.evaluator, decision=ev.decision,
                                     comment=ev.comment, tags=ev.tags, **scores)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"id": eid, "evaluations": mem.evaluations_for(cid)}

    @app.post("/api/compose")
    def compose_endpoint(req: ComposeRequest) -> dict:
        t0 = time.perf_counter()
        if req.ensemble is not None and req.ensemble not in ENSEMBLES:
            raise HTTPException(422, f"ensemble deve ser um de {sorted(ENSEMBLES)}")
        request = None
        if req.prompt:
            request = parse(req.prompt, default_seed=req.seed)
            params = request.params
        else:
            params = CompositionParams(key=req.key, scale=req.scale, bpm=req.bpm, seed=req.seed)
        params.harmony_model, params.rhythm_model = req.harmony_model, req.rhythm_model
        if req.ensemble is not None:  # escolha explicita vence o texto; bateria so se o texto pedir
            params.ensemble = list(ENSEMBLES[req.ensemble])
            params.drums = bool(req.prompt) and asks_for_drums(req.prompt)
            if request:
                request.recognized["ensemble"] = req.ensemble
        brain = None
        try:
            if req.brain:
                fix = tuple(k for k, d in (("harmony_model", "heuristic"), ("rhythm_model", "cells"))
                            if getattr(params, k) != d)
                res = GenesisBrain(BrainConfig(candidates_per_round=req.candidates,
                                               max_rounds=req.rounds, repair=req.repair),
                                   memory=mem).run(params, fix=fix)
                g, brain = res.best.gmr, res.report()
            else:
                g = compose(params)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        g.metrics = evaluate(g)
        if request:
            g.constraints["request"] = {"text": request.text, "recognized": request.recognized,
                                        "unsupported": request.unsupported}
        d = out_dir / g.id
        d.mkdir(parents=True, exist_ok=True)
        gpath = d / f"{g.id}.gmr.json"
        gpath.write_text(g.model_dump_json(), encoding="utf-8")
        apath = audio_path(g)
        mem.record_composition(g, {gpath.name: str(gpath), apath.name: str(apath)})
        cache[g.id] = g
        return {"id": g.id, "seconds": round(time.perf_counter() - t0, 2),
                "request": g.constraints.get("request"), "brain": brain,
                "params": asdict(params) if not req.brain else None}

    # ------------------------------------------------------------ A/B cego

    def ab_session(sid: str) -> dict:
        s = mem.get_ab_session(sid)
        if s is None:
            raise HTTPException(404, f"sessão {sid!r} não encontrada")
        return s

    @app.get("/api/ab/factors")
    def ab_factors() -> dict:
        r = detect()
        avail = {"rhythm_model": r.rhythm_models, "harmony_model": r.harmony_models}
        return {f: {"levels": list(lv), "available": all(x in avail[f] for x in lv)}
                for f, lv in blind_ab.FACTORS.items()}

    @app.get("/api/ab/sessions")
    def ab_sessions() -> list[dict]:
        return [blind_ab.public_view(s) for s in mem.list_ab_sessions()]

    @app.post("/api/ab/sessions")
    def ab_create(req: ABSessionRequest) -> dict:
        r = detect()
        avail = {"rhythm_model": r.rhythm_models, "harmony_model": r.harmony_models}
        try:
            s = blind_ab.create_session(mem, req.factor, req.n_pairs, req.seed, req.bpm,
                                        available=tuple(avail.get(req.factor, ())))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return blind_ab.public_view(s)

    @app.get("/api/ab/sessions/{sid}")
    def ab_get(sid: str) -> dict:
        return blind_ab.public_view(ab_session(sid))

    @app.get("/api/ab/sessions/{sid}/pairs/{index}/{side}/audio")
    def ab_audio(sid: str, index: int, side: str) -> FileResponse:
        s = ab_session(sid)
        if side not in ("A", "B") or not 0 <= index < len(s["pairs"]):
            raise HTTPException(404, "par ou lado inexistente")
        g, _ = load_gmr(s["pairs"][index][side], blind_ok=True)
        # nome de arquivo neutro: o id da composição não aparece para quem avalia
        return FileResponse(audio_path(g), media_type="audio/mpeg",
                            headers={"Cache-Control": "no-store"})

    @app.post("/api/ab/sessions/{sid}/pairs/{index}")
    def ab_rate(sid: str, index: int, req: ABRatingRequest) -> dict:
        ab_session(sid)
        try:
            return blind_ab.rate_pair(mem, sid, index, req.A.scores(), req.B.scores(),
                                      req.preference, req.comment)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/experiments")
    def experiments() -> list[dict]:
        return [{"id": e["id"], "name": e["name"], "created_at": e["created_at"],
                 "hypothesis": e["hypothesis"], "conclusion": e["conclusion"]}
                for e in reversed(mem.list_experiments())]

    @app.get("/api/preferences")
    def preferences() -> dict:
        return mem.preference_summary()

    if serve_ui and DIST.is_dir():
        app.mount("/", StaticFiles(directory=DIST, html=True), name="studio")
    return app


# GENESIS_DB / GENESIS_OUT: outro banco e pasta de saída (ex.: testar a interface sem tocar na
# memória real).
app = create_app(Path(os.environ.get("GENESIS_DB", DEFAULT_DB)),
                 Path(os.environ.get("GENESIS_OUT", ROOT / "outputs" / "studio")))
