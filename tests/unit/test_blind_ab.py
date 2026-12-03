import pytest

from core.evaluation import blind_ab
from core.memory.store import SCHEMA_VERSION, GenesisMemory

FACTOR = "harmony_model"  # não exige PyTorch


@pytest.fixture
def mem(tmp_path):
    return GenesisMemory(tmp_path / "m.db")


def test_plan_is_deterministic_and_balanced_enough():
    a = blind_ab.plan_pairs(FACTOR, 30, seed=5)
    assert a == blind_ab.plan_pairs(FACTOR, 30, seed=5)
    assert a != blind_ab.plan_pairs(FACTOR, 30, seed=6)
    for p in a:
        assert {p["A_level"], p["B_level"]} == {"heuristic", "pop909"}
    flips = sum(p["A_level"] == "pop909" for p in a)
    assert 5 <= flips <= 25  # a ordem é sorteada, não fixa


def test_plan_rejects_bad_input():
    with pytest.raises(ValueError):
        blind_ab.plan_pairs("timbre", 3, 0)
    with pytest.raises(ValueError):
        blind_ab.plan_pairs(FACTOR, 0, 0)


def test_sign_test_values():
    assert blind_ab.sign_test_p(0, 0) is None
    assert blind_ab.sign_test_p(3, 3) == 1.0
    assert blind_ab.sign_test_p(10, 0) == pytest.approx(2 / 1024)
    assert blind_ab.sign_test_p(8, 2) == pytest.approx(2 * (1 + 10 + 45) / 1024)


def test_session_lifecycle(mem):
    s = blind_ab.create_session(mem, FACTOR, 3, seed=1)
    assert mem.stats()["schema_version"] == SCHEMA_VERSION
    assert blind_ab.create_session(mem, FACTOR, 3, seed=1)["id"] == s["id"]  # idempotente
    ids = {p[side] for p in s["pairs"] for side in "AB"}
    assert len(ids) == 6 and mem.blinded_ids() == ids

    view = blind_ab.public_view(s)
    assert view["status"] == "open" and view["results"] is None
    leaked = {"A", "B", "A_level", "B_level", "seed", "preference", "overall"}
    assert all(not (leaked & set(p)) for p in view["pairs"])

    with pytest.raises(ValueError, match="1 a 5"):
        blind_ab.rate_pair(mem, s["id"], 0, {"overall": 4}, {"overall": 9}, "A")
    assert mem.stats()["evaluations"] == 0  # nada gravado pela metade

    # prefere sempre o lado com nível "pop909"
    for i, p in enumerate(s["pairs"]):
        pref = "A" if p["A_level"] == "pop909" else "B"
        a, b = ({"overall": 5}, {"overall": 2}) if pref == "A" else ({"overall": 2}, {"overall": 5})
        out = blind_ab.rate_pair(mem, s["id"], i, a, b, pref)
        with pytest.raises(ValueError):
            blind_ab.rate_pair(mem, s["id"], i, a, b, pref)
    assert out["status"] == "closed" and mem.blinded_ids() == set()
    r = out["results"]
    assert r["preference"] == {"heuristic": 0, "pop909": 3, "none": 0}
    assert r["mean_overall"] == {"heuristic": 2.0, "pop909": 5.0}
    assert r["overall_diff"]["mean"] == 3.0 and r["preference_sign_test_p"] == pytest.approx(0.25)
    assert r["conclusion"].startswith("inconclusivo")
    assert out["pairs"][0]["A_level"] in ("heuristic", "pop909")  # chave revelada
    assert len(mem.rated(tag="ab_blind")) == 6 and mem.rated(tag="outra") == []
    assert mem.list_experiments()[-1]["name"] == "ab_blind_harmony_model"
    with pytest.raises(ValueError, match="encerrada"):
        blind_ab.rate_pair(mem, s["id"], 0, {"overall": 3}, {"overall": 3}, "none")


def test_unavailable_model_refused(mem):
    with pytest.raises(ValueError, match="indisponível"):
        blind_ab.create_session(mem, FACTOR, 2, seed=1, available=("heuristic",))
