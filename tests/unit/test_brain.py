import pytest

from core.brain import brain as br
from core.brain.brain import BrainConfig, GenesisBrain, State, preference_bonus
from core.brain.resources import Resources, detect
from core.memory.store import GenesisMemory
from engines.composer.composer import CompositionParams, compose
from engines.critic.metrics import evaluate
from engines.critic.score import CriticProfile, closeness, in_band, score

ONLY_SYMBOLIC = Resources(("heuristic", "pop909"), ("cells",), ())
FAST = {"drums": False}


def _params(**kw):
    return CompositionParams(**({"key": "C", "scale": "major", "seed": 3} | FAST | kw))


# --- Crítico --------------------------------------------------------------------------------


def test_score_helpers():
    assert closeness(0.5, 0.5, 0.5) == 1 and closeness(1.0, 0.5, 0.5) == 0
    assert closeness(0.75, 0.5, 0.5) == pytest.approx(0.5)
    assert in_band(12, 10, 19, 12) == 1 and in_band(4, 10, 19, 12) == pytest.approx(0.5)
    assert in_band(40, 10, 19, 12) == 0


def test_score_is_bounded_gated_and_configurable():
    m = evaluate(compose(_params()))
    s = score(m)
    assert s.passes_constraints and 0 <= s.objective <= 1 and s.total == s.objective
    assert set(s.components) == set(CriticProfile().weights)
    broken = {**m, "constraints": {**m["constraints"], "key_ok": False}}
    sb = score(broken)
    assert not sb.passes_constraints and sb.failed_constraints == ("key_ok",)
    assert sb.rank_key() < s.rank_key()  # violar restrição perde mesmo com objetivo igual
    only_vl = CriticProfile(weights={"voice_leading": 1.0})
    assert score(m, only_vl).objective == s.components["voice_leading"]
    assert score(m, preference=1.0).total == pytest.approx(s.objective + 0.2)


# --- Recursos -------------------------------------------------------------------------------


def test_resources_report_missing_checkpoint(tmp_path):
    r = detect(str(tmp_path / "nada.pt"))
    assert "heuristic" in r.harmony_models and r.rhythm_models == ("cells",)
    assert any("ritmo neural" in n for n in r.notes)


# --- Brain ----------------------------------------------------------------------------------


def test_brain_state_machine_trace_and_selection():
    b = GenesisBrain(BrainConfig(candidates_per_round=3, max_rounds=2, target_objective=2.0),
                     resources=ONLY_SYMBOLIC)
    r = b.run(_params())
    states = [t["state"] for t in r.trace]
    assert states == ["interpret", "plan", "generate", "evaluate", "generate", "evaluate",
                      "select", "done"]
    assert r.stop_reason == "max_rounds" and len(r.candidates) == 6
    best = max(r.candidates, key=lambda c: (*c.score.rank_key(), -c.index))
    assert r.best is best and r.best.gmr.constraints["brain"]["chosen"] == best.index
    assert r.candidates[0].params.seed == 3  # candidato 0 = geração única original
    assert {c.params.harmony_model for c in r.candidates} == {"heuristic", "pop909"}


def test_brain_is_deterministic_and_respects_fixed_models():
    cfg = BrainConfig(candidates_per_round=2, max_rounds=1)
    r1 = GenesisBrain(cfg, resources=ONLY_SYMBOLIC).run(_params(), fix=("harmony_model",))
    r2 = GenesisBrain(cfg, resources=ONLY_SYMBOLIC).run(_params(), fix=("harmony_model",))
    assert [c.summary()["seed"] for c in r1.candidates] == [c.summary()["seed"] for c in r2.candidates]
    assert r1.best.gmr.id == r2.best.gmr.id
    assert {c.params.harmony_model for c in r1.candidates} == {"heuristic"}


def test_brain_stops_at_target_and_on_time_budget():
    r = GenesisBrain(BrainConfig(candidates_per_round=2, max_rounds=5, target_objective=0.0),
                     resources=ONLY_SYMBOLIC).run(_params())
    assert r.stop_reason == "target_reached" and len(r.candidates) == 2
    ticks = iter(range(0, 10_000, 100))  # relógio falso: cada leitura avança 100 s
    r = GenesisBrain(BrainConfig(candidates_per_round=3, max_rounds=5, time_budget_s=150,
                                 target_objective=2.0),
                     resources=ONLY_SYMBOLIC, clock=lambda: next(ticks)).run(_params())
    assert r.stop_reason == "time_budget" and 1 <= len(r.candidates) < 15


def test_invalid_transition_and_unavailable_model_are_rejected():
    b = GenesisBrain(resources=ONLY_SYMBOLIC)
    with pytest.raises(RuntimeError):
        b._go(State.SELECT)  # INTERPRET → SELECT não existe
    with pytest.raises(ValueError):
        GenesisBrain(resources=ONLY_SYMBOLIC).run(_params(rhythm_model="neural"))


def test_failing_candidate_does_not_crash_brain(monkeypatch):
    real = br.compose

    def flaky(p):
        if p.seed == 3:
            raise RuntimeError("falha simulada")
        return real(p)

    monkeypatch.setattr(br, "compose", flaky)
    r = GenesisBrain(BrainConfig(candidates_per_round=3, max_rounds=1),
                     resources=ONLY_SYMBOLIC).run(_params())
    assert r.candidates[0].error.startswith("RuntimeError") and r.best.index != 0


def test_natural_language_request_and_record(tmp_path):
    mem = GenesisMemory(tmp_path / "m.db")
    r = GenesisBrain(BrainConfig(candidates_per_round=2, max_rounds=1), memory=mem,
                     resources=ONLY_SYMBOLIC).run("Peça curta em Ré menor com piano", seed=5,
                                                  record=True)
    assert r.request is not None and r.best.gmr.key_name == "D minor"
    assert r.memory_id and mem.get_composition(r.memory_id)
    assert mem.stats()["experiments"] == 1 and r.trace[-2]["state"] == "record"


def test_preference_bonus_uses_only_well_supported_features(tmp_path):
    g = compose(_params())
    assert preference_bonus(g, None, 3) == 0.0
    mem = GenesisMemory(tmp_path / "p.db")
    ids = [mem.record_composition(compose(_params(seed=s))) for s in range(4)]
    for i in ids[:3]:
        mem.add_evaluation(i, overall=5)
    mem.add_evaluation(ids[3], overall=1)  # mesma escala/tonalidade; média geral = 4
    summ = mem.preference_summary()
    # todas as 4 têm as mesmas características ⇒ média da característica = média geral ⇒ 0
    assert preference_bonus(g, summ, 3) == pytest.approx(0.0)
    assert preference_bonus(g, summ, 5) == 0.0  # n insuficiente
    other = compose(CompositionParams(key="A", scale="minor", seed=1, drums=False))
    mem.add_evaluation(mem.record_composition(other), overall=1)
    mem.add_evaluation(mem.record_composition(other), overall=1)  # idempotente: mesma composição
    summ = mem.preference_summary()  # geral = (5+5+5+1+1+1)/6 = 3; C maior = 4 (n=4)
    assert preference_bonus(g, summ, 3) > 0
