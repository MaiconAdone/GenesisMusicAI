"""Memoria persistente em SQLite (MASTER_PROMPT §18-19).

- Episodica: composicoes geradas (parametros, seed, versoes, metricas, arquivos, hash da GMR).
- Preferencias: avaliacoes humanas (notas 1-5 por criterio, decisao, comentario).
- Experimental: experimentos (hipotese, configuracao, resultados, conclusao).

Armazenar nao e treinar: `preference_summary` apenas agrega avaliacoes; nenhum peso e alterado.
Toda escrita registra data UTC; nao ha exclusao (memoria auditavel).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from core.gmr.schema import GMR

SCHEMA_VERSION = 2  # 2: tabela ab_sessions (sessões A/B cegas); migração aditiva
DEFAULT_DB = Path(__file__).resolve().parents[2] / "memory" / "genesis.db"
CRITERIA = ("overall", "melody", "harmony", "rhythm", "form", "originality")
DECISIONS = ("approved", "rejected", "neutral")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS compositions (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    seed INTEGER NOT NULL,
    key_name TEXT NOT NULL,
    scale TEXT NOT NULL,
    bpm REAL NOT NULL,
    bars INTEGER NOT NULL,
    duration_s REAL NOT NULL,
    composer_version TEXT NOT NULL,
    gmr_version TEXT NOT NULL,
    gmr_sha256 TEXT NOT NULL,
    constraint_satisfaction REAL,
    request_text TEXT,
    features_json TEXT NOT NULL,
    params_json TEXT NOT NULL,
    metrics_json TEXT NOT NULL,
    files_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS evaluations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    composition_id TEXT NOT NULL REFERENCES compositions(id),
    evaluator TEXT NOT NULL,
    created_at TEXT NOT NULL,
    overall INTEGER NOT NULL CHECK (overall BETWEEN 1 AND 5),
    melody INTEGER CHECK (melody BETWEEN 1 AND 5),
    harmony INTEGER CHECK (harmony BETWEEN 1 AND 5),
    rhythm INTEGER CHECK (rhythm BETWEEN 1 AND 5),
    form INTEGER CHECK (form BETWEEN 1 AND 5),
    originality INTEGER CHECK (originality BETWEEN 1 AND 5),
    decision TEXT NOT NULL CHECK (decision IN ('approved', 'rejected', 'neutral')),
    tags_json TEXT NOT NULL DEFAULT '[]',
    comment TEXT
);
CREATE INDEX IF NOT EXISTS idx_eval_comp ON evaluations(composition_id);
CREATE TABLE IF NOT EXISTS experiments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL,
    hypothesis TEXT NOT NULL,
    config_json TEXT NOT NULL,
    results_json TEXT NOT NULL,
    conclusion TEXT
);
CREATE TABLE IF NOT EXISTS ab_sessions (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    factor TEXT NOT NULL,
    seed INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('open', 'closed')),
    config_json TEXT NOT NULL,
    pairs_json TEXT NOT NULL,
    results_json TEXT
);
"""


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def features_of(g: GMR) -> dict:
    """Caracteristicas comparaveis entre composicoes (usadas para agregar preferencias)."""
    p = g.provenance.parameters
    return {
        "key": g.key_name, "scale": g.scale, "bpm_band": _bpm_band(g.bpm),
        "modulation": bool(p.get("modulation")), "counterpoint": bool(p.get("counterpoint")),
        "polyrhythm": bool(p.get("polyrhythm")), "drums": bool(p.get("drums", True)),
        "plr_reharmonization": (p.get("plr_reharm_prob") or 0) > 0,
        "melody_instrument": (p.get("instruments") or {}).get("melody", {}).get("name"),
        "harmony_model": p.get("harmony_model", "heuristic"),
        "rhythm_model": p.get("rhythm_model", "cells"),
    }


def gmr_fingerprint(g: GMR) -> str:
    """SHA-256 do conteudo musical da GMR (sem data de criacao, metricas e pedido): mesma seed e
    mesmos parametros => mesma impressao digital."""
    d = g.model_dump(mode="json")
    d["provenance"].pop("created_at", None)
    d.pop("metrics", None)
    d.get("constraints", {}).pop("request", None)
    return hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def recorded_fingerprint(g: GMR, recorded_params: dict) -> str:
    """Impressao digital de `g` restrita aos parametros que existiam quando a composicao foi gravada.

    Parametros acrescentados depois (ex.: `rhythm_model` na v0.10) entram com o valor padrao na
    regeneracao e mudariam a impressao sem mudar a musica; aqui eles nao contam."""
    h = g.model_copy(deep=True)
    h.provenance.parameters = {k: v for k, v in h.provenance.parameters.items() if k in recorded_params}
    return gmr_fingerprint(h)


def _bpm_band(bpm: float) -> str:
    return "lento (<80)" if bpm < 80 else "moderado (80-119)" if bpm < 120 else "rapido (>=120)"


class GenesisMemory:
    def __init__(self, path: str | Path = DEFAULT_DB):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as con, con:
            version = con.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise RuntimeError(f"banco em versao {version} > suportada {SCHEMA_VERSION}")
            con.executescript(_SCHEMA)
            con.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.path)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        return con

    # ------------------------------------------------------------------ composicoes (episodica)

    def record_composition(self, g: GMR, files: dict | None = None) -> str:
        """Insere ou atualiza (mesmo id => mesma composicao deterministica). Retorna o id."""
        sha = gmr_fingerprint(g)
        req = (g.constraints.get("request") or {}).get("text")
        bars = sum(s.bars for s in g.sections)
        row = {
            "id": g.id, "title": g.title, "seed": g.seed, "key_name": g.key_name, "scale": g.scale,
            "bpm": g.bpm, "bars": bars, "duration_s": round(bars * g.beats_per_bar * 60 / g.bpm, 3),
            "composer_version": g.provenance.generator.split("/")[-1], "gmr_version": g.gmr_version,
            "gmr_sha256": sha, "constraint_satisfaction": g.metrics.get("constraint_satisfaction"),
            "request_text": req, "features_json": json.dumps(features_of(g), ensure_ascii=False),
            "params_json": json.dumps(g.provenance.parameters, ensure_ascii=False, default=str),
            "metrics_json": json.dumps(g.metrics, ensure_ascii=False, default=str),
            "files_json": json.dumps(files or {}, ensure_ascii=False, default=str),
        }
        now = _now()
        with closing(self._connect()) as con, con:
            con.execute(
                f"INSERT INTO compositions ({', '.join(row)}, created_at, updated_at) "
                f"VALUES ({', '.join('?' * len(row))}, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET " + ", ".join(f"{k}=excluded.{k}" for k in row if k != "id")
                + ", updated_at=excluded.updated_at",
                (*row.values(), now, now))
        return g.id

    def get_composition(self, comp_id: str) -> dict | None:
        with closing(self._connect()) as con:
            r = con.execute("SELECT * FROM compositions WHERE id = ? OR id LIKE ?",
                            (comp_id, comp_id + "%")).fetchall()
        if len(r) != 1:
            return None
        return _decode(dict(r[0]))

    def list_compositions(self, key: str | None = None, scale: str | None = None,
                          min_rating: float | None = None, limit: int = 50) -> list[dict]:
        q = ("SELECT c.id, c.title, c.key_name, c.scale, c.bpm, c.bars, c.seed, c.updated_at, "
             "c.constraint_satisfaction, COUNT(e.id) AS n_evals, AVG(e.overall) AS mean_overall "
             "FROM compositions c LEFT JOIN evaluations e ON e.composition_id = c.id WHERE 1=1")
        args: list = []
        if key:
            q += " AND c.key_name LIKE ?"
            args.append(key + "%")
        if scale:
            q += " AND c.scale = ?"
            args.append(scale)
        q += " GROUP BY c.id"
        if min_rating is not None:
            q += " HAVING AVG(e.overall) >= ?"
            args.append(min_rating)
        q += " ORDER BY c.updated_at DESC, c.id LIMIT ?"
        args.append(limit)
        with closing(self._connect()) as con:
            return [dict(r) for r in con.execute(q, args)]

    # ------------------------------------------------------------------ avaliacoes humanas

    def add_evaluation(self, composition_id: str, overall: int, *, evaluator: str = "user",
                       decision: str = "neutral", comment: str | None = None,
                       tags: list[str] | None = None, **scores: int | None) -> int:
        unknown = set(scores) - set(CRITERIA)
        if unknown:
            raise ValueError(f"criterios desconhecidos: {sorted(unknown)}")
        values = {"overall": overall, **{k: v for k, v in scores.items() if v is not None}}
        for k, v in values.items():
            if not isinstance(v, int) or not 1 <= v <= 5:
                raise ValueError(f"{k} deve ser inteiro de 1 a 5 (recebido {v!r})")
        if decision not in DECISIONS:
            raise ValueError(f"decision deve ser um de {DECISIONS}")
        comp = self.get_composition(composition_id)
        if comp is None:
            raise KeyError(f"composicao nao encontrada (ou prefixo ambiguo): {composition_id}")
        cols = ["composition_id", "evaluator", "created_at", "decision", "tags_json", "comment", *values]
        args = [comp["id"], evaluator, _now(), decision, json.dumps(tags or [], ensure_ascii=False),
                comment, *values.values()]
        with closing(self._connect()) as con, con:
            cur = con.execute(f"INSERT INTO evaluations ({', '.join(cols)}) "
                              f"VALUES ({', '.join('?' * len(cols))})", args)
            return int(cur.lastrowid)

    def rated(self, tag: str | None = None) -> list[dict]:
        """Uma linha por avaliação, com as métricas e características da composição avaliada.
        `tag` restringe às avaliações com essa etiqueta (ex.: "ab_blind")."""
        with closing(self._connect()) as con:
            rows = con.execute(
                "SELECT e.*, c.metrics_json, c.features_json FROM evaluations e "
                "JOIN compositions c ON c.id = e.composition_id ORDER BY e.id").fetchall()
        out = [_decode(dict(r)) for r in rows]
        return out if tag is None else [r for r in out if tag in r["tags"]]

    def evaluations_for(self, composition_id: str) -> list[dict]:
        comp = self.get_composition(composition_id)
        if comp is None:
            return []
        with closing(self._connect()) as con:
            rows = con.execute("SELECT * FROM evaluations WHERE composition_id = ? ORDER BY id",
                               (comp["id"],)).fetchall()
        return [_decode(dict(r)) for r in rows]

    def preference_summary(self) -> dict:
        """Agrega avaliacoes por caracteristica: media de 'overall', n e taxa de aprovacao.
        Apenas estatistica descritiva (sem significancia); n pequeno deve ser lido com cautela."""
        with closing(self._connect()) as con:
            rows = con.execute(
                "SELECT c.features_json, e.overall, e.decision, e.melody, e.harmony, e.rhythm, e.form, "
                "e.originality FROM evaluations e JOIN compositions c ON c.id = e.composition_id"
            ).fetchall()
        total = len(rows)
        by: dict[str, dict[str, list]] = {}
        crit: dict[str, list[int]] = {c: [] for c in CRITERIA}
        for r in rows:
            feats = json.loads(r["features_json"])
            for name, val in feats.items():
                by.setdefault(name, {}).setdefault(str(val), []).append((r["overall"], r["decision"]))
            for c in CRITERIA:
                if r[c] is not None:
                    crit[c].append(r[c])
        def agg(items):
            n = len(items)
            return {"n": n, "mean_overall": round(sum(i[0] for i in items) / n, 3),
                    "approval_rate": round(sum(i[1] == "approved" for i in items) / n, 3)}
        return {
            "evaluations": total,
            "criteria_mean": {c: (round(sum(v) / len(v), 3) if v else None) for c, v in crit.items()},
            "by_feature": {f: {v: agg(items) for v, items in sorted(vals.items())}
                           for f, vals in sorted(by.items())},
        }

    # ------------------------------------------------------------------ experimentos

    def record_experiment(self, name: str, hypothesis: str, config: dict, results: dict,
                          conclusion: str | None = None) -> int:
        with closing(self._connect()) as con, con:
            cur = con.execute(
                "INSERT INTO experiments (name, created_at, hypothesis, config_json, results_json, conclusion) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (name, _now(), hypothesis, json.dumps(config, ensure_ascii=False, default=str),
                 json.dumps(results, ensure_ascii=False, default=str), conclusion))
            return int(cur.lastrowid)

    # ------------------------------------------------------------------ sessões A/B cegas

    def create_ab_session(self, sid: str, factor: str, seed: int, config: dict,
                          pairs: list[dict]) -> None:
        now = _now()
        with closing(self._connect()) as con, con:
            con.execute("INSERT INTO ab_sessions (id, created_at, updated_at, factor, seed, status, "
                        "config_json, pairs_json) VALUES (?, ?, ?, ?, ?, 'open', ?, ?)",
                        (sid, now, now, factor, seed, json.dumps(config, ensure_ascii=False),
                         json.dumps(pairs, ensure_ascii=False)))

    def get_ab_session(self, sid: str) -> dict | None:
        with closing(self._connect()) as con:
            r = con.execute("SELECT * FROM ab_sessions WHERE id = ?", (sid,)).fetchone()
        return _decode(dict(r)) if r else None

    def update_ab_session(self, sid: str, pairs: list[dict], status: str = "open",
                          results: dict | None = None) -> None:
        with closing(self._connect()) as con, con:
            con.execute("UPDATE ab_sessions SET pairs_json = ?, status = ?, results_json = ?, "
                        "updated_at = ? WHERE id = ?",
                        (json.dumps(pairs, ensure_ascii=False), status,
                         None if results is None else json.dumps(results, ensure_ascii=False),
                         _now(), sid))

    def list_ab_sessions(self) -> list[dict]:
        with closing(self._connect()) as con:
            rows = con.execute("SELECT * FROM ab_sessions ORDER BY created_at DESC, id").fetchall()
        return [_decode(dict(r)) for r in rows]

    def blinded_ids(self) -> set[str]:
        """Composições de sessões A/B abertas (devem ficar ocultas até o fim da sessão)."""
        return {p[side] for s in self.list_ab_sessions() if s["status"] == "open"
                for p in s["pairs"] for side in ("A", "B")}

    def list_experiments(self) -> list[dict]:
        with closing(self._connect()) as con:
            return [_decode(dict(r)) for r in con.execute("SELECT * FROM experiments ORDER BY id")]

    def stats(self) -> dict:
        with closing(self._connect()) as con:
            return {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                    for t in ("compositions", "evaluations", "experiments")} | {
                "schema_version": con.execute("PRAGMA user_version").fetchone()[0], "path": str(self.path)}


def _decode(row: dict) -> dict:
    for k in list(row):
        if k.endswith("_json") and row[k] is not None:
            row[k[:-5]] = json.loads(row.pop(k))
    return row
