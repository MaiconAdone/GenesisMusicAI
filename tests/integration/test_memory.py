import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from core.memory.store import SCHEMA_VERSION, GenesisMemory, features_of, gmr_fingerprint
from engines.composer.composer import CompositionParams, SectionSpec, compose
from engines.critic.metrics import evaluate

ROOT = Path(__file__).resolve().parents[2]
FORM = [SectionSpec("A", 4, 0.5), SectionSpec("B", 4, 0.8), SectionSpec("A2", 4, 0.5)]


def _g(**kw):
    g = compose(CompositionParams(form=FORM, **kw))
    g.metrics = evaluate(g)
    return g


@pytest.fixture
def mem(tmp_path):
    return GenesisMemory(tmp_path / "m.db")


def test_schema_version_and_fk(mem):
    assert mem.stats()["schema_version"] == SCHEMA_VERSION
    con = sqlite3.connect(mem.path)
    con.execute("PRAGMA foreign_keys = ON")
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO evaluations (composition_id, evaluator, created_at, overall, decision) "
                    "VALUES ('nao-existe', 'x', 'now', 3, 'neutral')")


def test_record_is_idempotent_and_complete(mem):
    g = _g(seed=1)
    cid = mem.record_composition(g, {"a.mid": "x"})
    assert mem.record_composition(g) == cid
    assert mem.stats()["compositions"] == 1
    c = mem.get_composition(cid[:6])  # prefixo
    assert c["seed"] == 1 and c["key_name"] == "D minor" and c["bars"] == 12
    assert c["constraint_satisfaction"] == 1.0 and len(c["gmr_sha256"]) == 64
    assert c["params"]["seed"] == 1 and c["features"]["scale"] == "minor"
    assert c["metrics"]["melody"]["notes"] > 0


def test_same_gmr_same_hash(mem, tmp_path):
    other = GenesisMemory(tmp_path / "o.db")
    a, b = _g(seed=3), _g(seed=3)
    mem.record_composition(a)
    other.record_composition(b)
    ca, cb = mem.get_composition(a.id), other.get_composition(b.id)
    assert ca["id"] == cb["id"] and ca["gmr_sha256"] == cb["gmr_sha256"]  # reprodutivel por seed
    assert gmr_fingerprint(_g(seed=4)) != ca["gmr_sha256"]


def test_evaluation_validation(mem):
    cid = mem.record_composition(_g(seed=2))
    with pytest.raises(ValueError):
        mem.add_evaluation(cid, 6)
    with pytest.raises(ValueError):
        mem.add_evaluation(cid, 3, melody=0)
    with pytest.raises(ValueError):
        mem.add_evaluation(cid, 3, decision="talvez")
    with pytest.raises(ValueError):
        mem.add_evaluation(cid, 3, timbre=4)
    with pytest.raises(KeyError):
        mem.add_evaluation("ffffffff", 3)
    eid = mem.add_evaluation(cid, 4, melody=5, decision="approved", comment="ok", tags=["climax"])
    ev = mem.evaluations_for(cid)
    assert len(ev) == 1 and ev[0]["id"] == eid and ev[0]["melody"] == 5 and ev[0]["tags"] == ["climax"]


def test_ambiguous_prefix_rejected(mem):
    a, b = _g(seed=4), _g(seed=5)
    mem.record_composition(a)
    mem.record_composition(b)
    assert mem.get_composition("") is None  # prefixo vazio casa com ambas


def test_preference_summary_math(mem):
    plain = mem.record_composition(_g(seed=10))
    cp = mem.record_composition(_g(seed=11, counterpoint=True))
    mem.add_evaluation(plain, 2, decision="rejected")
    mem.add_evaluation(cp, 5, harmony=4, decision="approved")
    mem.add_evaluation(cp, 4, decision="approved")
    s = mem.preference_summary()
    assert s["evaluations"] == 3
    assert s["by_feature"]["counterpoint"]["True"] == {"n": 2, "mean_overall": 4.5, "approval_rate": 1.0}
    assert s["by_feature"]["counterpoint"]["False"] == {"n": 1, "mean_overall": 2.0, "approval_rate": 0.0}
    assert s["criteria_mean"]["harmony"] == 4.0 and s["criteria_mean"]["melody"] is None
    lst = mem.list_compositions(min_rating=4)
    assert [c["id"] for c in lst] == [cp] and lst[0]["n_evals"] == 2


def test_features_of():
    f = features_of(_g(seed=1, modulation=("F", "major"), counterpoint=True, drums=False))
    assert f["modulation"] and f["counterpoint"] and not f["drums"] and f["bpm_band"].startswith("moderado")


def test_experiments(mem):
    eid = mem.record_experiment("beam", "feixe maior reduz falhas", {"beam": 24}, {"fail": 0}, "ok")
    assert mem.list_experiments()[0]["id"] == eid and mem.list_experiments()[0]["config"] == {"beam": 24}


def test_newer_schema_refused(tmp_path):
    p = tmp_path / "n.db"
    con = sqlite3.connect(p)
    con.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")
    con.close()
    with pytest.raises(RuntimeError):
        GenesisMemory(p)


def test_cli_end_to_end(tmp_path):
    db = tmp_path / "cli.db"
    py = sys.executable

    def run(*a):
        return subprocess.run([py, *a], cwd=ROOT, capture_output=True, text=True, check=False)

    r = run("scripts/compose.py", "--seed", "3", "--formats", "musicxml", "--out", str(tmp_path / "o"),
            "--db", str(db))
    assert r.returncode == 0, r.stderr
    comps = json.loads(run("scripts/memory.py", "--db", str(db), "list").stdout)
    assert len(comps) == 1
    cid = comps[0]["id"]
    assert run("scripts/memory.py", "--db", str(db), "rate", cid[:5], "--overall", "3",
               "--decision", "approved").returncode == 0
    assert run("scripts/memory.py", "--db", str(db), "rate", "zzzz", "--overall", "3").returncode == 1
    shown = json.loads(run("scripts/memory.py", "--db", str(db), "show", cid).stdout)
    assert shown["evaluations"][0]["overall"] == 3
    prefs = json.loads(run("scripts/memory.py", "--db", str(db), "prefs").stdout)
    assert prefs["evaluations"] == 1

def test_cli_does_not_overwrite_other_composition(tmp_path):
    """Dois pedidos diferentes com o mesmo tom/seed iam para a mesma pasta e o segundo apagava os
    arquivos do primeiro (achado da auditoria de 2026-12-04)."""
    db, out = tmp_path / "c.db", tmp_path / "o"

    def run(prompt):
        r = subprocess.run([sys.executable, "scripts/compose.py", "--prompt", prompt, "--formats",
                            "musicxml", "--no-wav", "--out", str(out), "--db", str(db)],
                           cwd=ROOT, capture_output=True, text=True, check=False)
        assert r.returncode == 0, r.stderr

    run("Peça em Ré menor")
    run("Peça em Ré menor com contramelodia e modulação para Fá maior")
    mem = GenesisMemory(db)
    recs = [mem.get_composition(c["id"]) for c in mem.list_compositions()]
    assert len(recs) == 2
    gmr_paths = [next(p for p in r["files"].values() if p.endswith(".gmr.json")) for r in recs]
    assert len(set(gmr_paths)) == 2
    for r, p in zip(recs, gmr_paths):
        assert json.loads(Path(p).read_text(encoding="utf-8"))["id"] == r["id"]
    # mesma composicao de novo: reaproveita a propria pasta (sem criar uma terceira)
    run("Peça em Ré menor")
    assert len({p.parent for p in out.rglob("*.gmr.json")}) == 2
