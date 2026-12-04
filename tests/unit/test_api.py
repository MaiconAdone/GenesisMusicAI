from dataclasses import asdict

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from api.server import create_app
from core.memory.store import GenesisMemory
from engines.composer.composer import CompositionParams, compose, params_from_dict


def test_params_from_dict_roundtrip():
    p = CompositionParams(key="D", scale="minor", seed=7, modulation=("F", "major"),
                         counterpoint=True)
    q = params_from_dict(asdict(p))
    assert q == p
    assert compose(q).id == compose(p).id


def test_params_from_dict_rejects_unknown():
    with pytest.raises(ValueError, match="desconhecidos"):
        params_from_dict({"key": "C", "nao_existe": 1})


@pytest.fixture
def client(tmp_path):
    app = create_app(db_path=tmp_path / "m.db", out_dir=tmp_path / "out", serve_ui=False)
    return TestClient(app)


def test_health_and_resources(client):
    assert client.get("/api/health").json()["status"] == "ok"
    r = client.get("/api/resources").json()
    assert "heuristic" in r["harmony_models"] and "cells" in r["rhythm_models"]
    assert r["memory"]["compositions"] == 0


def test_compose_open_audio_rate(client, tmp_path):
    r = client.post("/api/compose", json={"key": "G", "scale": "major", "bpm": 110, "seed": 3})
    assert r.status_code == 200, r.text
    cid = r.json()["id"]
    assert [c["id"] for c in client.get("/api/compositions").json()] == [cid]

    d = client.get(f"/api/compositions/{cid}").json()
    assert d["gmr"]["key"] == "G major" and d["origin"]["verified"]
    assert d["gmr"]["tracks"] and d["gmr"]["beats"] > 0
    assert len(d["gmr"]["progression"]) == len(d["gmr"]["chords"])
    assert 0 <= d["critic"]["objective"] <= 1 and d["critic"]["components"]

    a = client.get(f"/api/compositions/{cid}/audio")
    assert a.status_code == 200 and a.headers["content-type"] == "audio/mpeg" and len(a.content) > 1000

    e = client.post(f"/api/compositions/{cid}/evaluations",
                    json={"overall": 4, "melody": 5, "decision": "approved", "tags": ["t"]})
    assert e.status_code == 200, e.text
    assert e.json()["evaluations"][0]["overall"] == 4
    assert client.post(f"/api/compositions/{cid}/evaluations", json={"overall": 9}).status_code == 422
    assert client.post(f"/api/compositions/{cid}/evaluations",
                       json={"overall": 3, "decision": "talvez"}).status_code == 422


def test_reopen_by_regeneration_is_verified(tmp_path):
    """Composição gravada sem arquivo GMR (ex.: via compose.py) é regenerada e conferida."""
    db = tmp_path / "m.db"
    from engines.critic.metrics import evaluate
    g = compose(CompositionParams(key="A", scale="minor", seed=11))
    g.metrics = evaluate(g)
    GenesisMemory(db).record_composition(g, {})
    c = TestClient(create_app(db_path=db, out_dir=tmp_path / "out", serve_ui=False))
    d = c.get(f"/api/compositions/{g.id}").json()
    assert d["origin"] == {"source": "regenerado", "verified": True}
    assert c.get("/api/compositions/inexistente").status_code == 404


def test_overwritten_file_is_not_served_and_old_params_still_verify(tmp_path):
    """Achados da auditoria de 2026-12-04: (1) se o .gmr.json do registro foi sobrescrito por outra
    composição, o Studio regenera em vez de servir a peça errada; (2) registros antigos sem os
    parâmetros acrescentados depois continuam verificáveis."""
    from engines.critic.metrics import evaluate
    from engines.synthesis.render import to_json
    db = tmp_path / "m.db"
    g = compose(CompositionParams(key="D", scale="minor", seed=42))
    g.metrics = evaluate(g)
    for k in ("harmony_model", "rhythm_model", "rhythm_checkpoint", "rhythm_temperature"):
        del g.provenance.parameters[k]  # como gravado antes da v0.8/v0.10
    other = compose(CompositionParams(key="D", scale="minor", seed=42, counterpoint=True,
                                      counterpoint_species=2))
    path = to_json(other, tmp_path / "shared.gmr.json")
    GenesisMemory(db).record_composition(g, {"shared.gmr.json": str(path)})
    c = TestClient(create_app(db_path=db, out_dir=tmp_path / "out", serve_ui=False))
    d = c.get(f"/api/compositions/{g.id}").json()
    assert d["gmr"]["id"] == g.id
    assert d["origin"] == {"source": "regenerado", "verified": True}
    assert not any(t["role"] == "counterpoint" for t in d["gmr"]["tracks"])


def test_compose_with_ensemble(client, tmp_path):
    ens = client.get("/api/resources").json()["ensembles"]
    assert {e["key"] for e in ens} == {"string_quartet", "piano_trio", "wind_quintet", "brass_quintet",
                                      "chamber_orchestra"}
    assert next(e for e in ens if e["key"] == "string_quartet")["instruments"] == \
        ["Violin", "Violin", "Viola", "Cello"]
    r = client.post("/api/compose", json={"key": "D", "scale": "minor", "seed": 2, "ensemble": "string_quartet"})
    assert r.status_code == 200, r.text
    d = client.get(f"/api/compositions/{r.json()['id']}").json()
    assert [t["name"] for t in d["gmr"]["tracks"]] == ["Violin", "Violin", "Viola", "Cello"]  # sem bateria
    assert "failed_constraints" in d["critic"] and "instrument_ranges_ok" not in d["critic"]["failed_constraints"]
    # escolha explicita vence o texto; bateria so quando pedida
    r2 = client.post("/api/compose", json={"prompt": "quarteto de cordas com bateria", "seed": 2,
                                           "ensemble": "brass_quintet"}).json()
    assert r2["request"]["recognized"]["ensemble"] == "brass_quintet"
    names = [t["name"] for t in client.get(f"/api/compositions/{r2['id']}").json()["gmr"]["tracks"]]
    assert names[0] == "Trumpet" and "Drums" in names
    assert client.post("/api/compose", json={"ensemble": "kazoo_band"}).status_code == 422
    # reabre por regeneracao a partir dos parametros gravados
    c = TestClient(create_app(db_path=tmp_path / "m.db", out_dir=tmp_path / "out2", serve_ui=False))
    for f in (tmp_path / "out").rglob("*.gmr.json"):
        f.unlink()
    assert c.get(f"/api/compositions/{r.json()['id']}").json()["origin"] == {"source": "regenerado",
                                                                          "verified": True}


def test_compose_from_prompt(client):
    r = client.post("/api/compose", json={"prompt": "uma peça em ré menor, 90 bpm", "seed": 1})
    assert r.status_code == 200, r.text
    assert r.json()["request"]["text"]
    d = client.get(f"/api/compositions/{r.json()['id']}").json()
    assert d["gmr"]["key"] == "D minor" and d["gmr"]["bpm"] == 90


def test_blind_ab_api_hides_until_closed(client):
    f = client.get("/api/ab/factors").json()
    assert f["harmony_model"]["available"]
    s = client.post("/api/ab/sessions", json={"factor": "harmony_model", "n_pairs": 2, "seed": 4})
    assert s.status_code == 200, s.text
    s = s.json()
    assert s["status"] == "open" and "A" not in s["pairs"][0]
    assert client.get("/api/compositions").json() == []  # ocultas da biblioteca
    a = client.get(f"/api/ab/sessions/{s['id']}/pairs/0/A/audio")
    assert a.status_code == 200 and a.headers["content-type"] == "audio/mpeg"
    assert client.get(f"/api/ab/sessions/{s['id']}/pairs/0/C/audio").status_code == 404
    body = {"A": {"overall": 4, "rhythm": 3}, "B": {"overall": 2}, "preference": "A"}
    assert client.post(f"/api/ab/sessions/{s['id']}/pairs/0",
                       json={**body, "preference": "X"}).status_code == 422
    r = client.post(f"/api/ab/sessions/{s['id']}/pairs/0", json=body).json()
    assert r["n_rated"] == 1 and r["results"] is None
    r = client.post(f"/api/ab/sessions/{s['id']}/pairs/1", json=body).json()
    assert r["status"] == "closed" and r["results"]["n_pairs"] == 2
    cid = r["pairs"][0]["A"]
    assert client.get(f"/api/compositions/{cid}").status_code == 200
    assert len(client.get("/api/compositions").json()) == 4
