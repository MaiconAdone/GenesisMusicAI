import pytest

from core.brain.brain import BrainConfig, GenesisBrain
from core.brain.resources import Resources
from core.memory.store import GenesisMemory
from engines.composer.composer import CompositionParams, compose
from engines.critic.metrics import evaluate
from engines.critic.validation import bootstrap_ci, permutation_p, ranks, spearman, validate
from engines.transformation.repair import smooth_leaps
from scientific_core.music_theory.scales import Scale

SYMB = Resources(("heuristic",), ("cells",), ())


def _g(seed=3, **kw):
    return compose(CompositionParams(**({"key": "C", "scale": "major", "seed": seed,
                                          "drums": False} | kw)))


# --- validação estatística ------------------------------------------------------------------


def test_ranks_average_ties():
    assert ranks([10, 20, 20, 5]) == [2.0, 3.5, 3.5, 1.0]


def test_spearman_known_values():
    assert spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)
    # 1 − 6Σd²/(n(n²−1)) sem empates: d = (0, 1, −1, 0) → 1 − 12/60 = 0.8
    assert spearman([1, 2, 3, 4], [1, 3, 2, 4]) == pytest.approx(0.8)
    assert spearman([1, 1, 1], [1, 2, 3]) is None  # sem variância


def test_permutation_and_bootstrap_behave():
    x = list(range(12))
    assert permutation_p(x, x, n=500) < 0.01  # monotônico perfeito
    p = permutation_p(x, [5, 1, 9, 0, 11, 3, 7, 2, 10, 6, 4, 8], n=500)
    assert 0.05 < p <= 1.0
    lo, hi = bootstrap_ci(x, [v + (v % 3) for v in x])
    assert -1 <= lo <= hi <= 1


def test_validate_flags_insufficient_and_uses_stored_metrics(tmp_path):
    mem = GenesisMemory(tmp_path / "v.db")
    for s, nota in zip(range(5), (1, 2, 3, 4, 5), strict=True):
        g = _g(seed=s)
        g.metrics = evaluate(g)
        mem.add_evaluation(mem.record_composition(g), overall=nota)
    res = validate(mem.rated(), min_n=20)
    assert res["n"] == 5 and res["compositions"] == 5 and res["status"] == "insuficiente"
    assert set(res["correlations"]) >= {"objective", "stepwise", "voice_leading"}
    assert validate(mem.rated(), min_n=5)["status"] == "ok"
    assert validate([], min_n=1)["n"] == 0


# --- reparo local ---------------------------------------------------------------------------


def test_smooth_leaps_keeps_strong_beats_scale_and_original():
    g = _g()
    before = [(n.start, n.pitch) for n in next(t for t in g.tracks if t.role == "melody").notes]
    r, rep = smooth_leaps(g)
    assert rep["applied"] and rep["changes"] > 0 and r.id != g.id
    assert [(n.start, n.pitch) for n in next(t for t in g.tracks if t.role == "melody").notes] \
        == before  # original intacto
    mel_r = sorted(next(t for t in r.tracks if t.role == "melody").notes, key=lambda n: n.start)
    old = dict(before)
    sc = Scale(0, "major")
    for n in mel_r:
        if n.start % 2.0 == 0:
            assert n.pitch == old[n.start]  # tempo forte preservado
        if n.pitch != old[n.start]:
            assert sc.contains(int(n.pitch))
    m0, m1 = evaluate(g), evaluate(r)
    assert m1["melody"]["stepwise_ratio"] >= m0["melody"]["stepwise_ratio"]
    assert all(m1["constraints"].values())
    assert r.constraints["repair"]["changes"] == rep["changes"]


def test_smooth_leaps_skips_counterpoint_and_respects_limit():
    g = _g(counterpoint=True)
    r, rep = smooth_leaps(g)
    assert r is g and not rep["applied"] and "contramelodia" in rep["reason"]
    _, rep1 = smooth_leaps(_g(), max_changes=1)
    assert rep1["changes"] == 1


def test_brain_repair_state_adds_repaired_candidate():
    cfg = BrainConfig(candidates_per_round=2, max_rounds=1, target_objective=2.0, repair=True)
    r = GenesisBrain(cfg, resources=SYMB).run(CompositionParams(key="C", scale="major", seed=3,
                                                               drums=False))
    states = [t["state"] for t in r.trace]
    assert states == ["interpret", "plan", "generate", "evaluate", "repair", "evaluate",
                      "select", "done"]
    rep = [c for c in r.candidates if c.origin.startswith("repair")]
    assert len(rep) == 1 and rep[0].score is not None and rep[0].summary()["repair_changes"] > 0
    off = GenesisBrain(BrainConfig(candidates_per_round=2, max_rounds=1, target_objective=2.0),
                       resources=SYMB).run(CompositionParams(key="C", scale="major", seed=3,
                                                             drums=False))
    assert "repair" not in [t["state"] for t in off.trace]
