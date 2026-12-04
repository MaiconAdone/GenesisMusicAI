"""Arranjador (v0.20.0): extensoes, ordem de registro, contraponto preservado e presets do parser."""

import pytest

from core.reasoning.nl_parser import parse
from engines.arrangement import arranger as A
from engines.arrangement.instruments import CATALOG, ENSEMBLES, by_program
from engines.composer.composer import CompositionParams, compose
from engines.critic.metrics import evaluate


def test_catalog_ranges_are_consistent():
    for inst in CATALOG.values():
        assert 21 <= inst.low < inst.high <= 108, inst.key
    # conversoes de transposicao (escrita -> real) conferidas a mao
    assert (CATALOG["clarinet"].low, CATALOG["clarinet"].high) == (50, 94)  # E3-C7 escrito, -2
    assert (CATALOG["horn"].low, CATALOG["horn"].high) == (35, 77)  # F#2-C6 escrito, -7
    assert (CATALOG["double_bass"].low, CATALOG["double_bass"].high) == (28, 60)  # -12
    assert all(k in CATALOG for ens in ENSEMBLES.values() for k in ens)
    assert by_program(42).key == "cello" and by_program(999) is None


def test_fold_and_line_cost():
    vln = CATALOG["violin"]
    assert A.fold(50, vln) == 62 and A.fold(110, vln) == 98 and A.fold(70, vln) == 70
    _, shift = A.line_cost([40, 43, 45], vln)
    assert shift == 24 and A._fit([40, 43, 45], vln, shift) == 0


def _arranged(ens, **kw):
    g = compose(CompositionParams(ensemble=ENSEMBLES[ens], **kw))
    return g, evaluate(g)


@pytest.mark.parametrize("ens", list(ENSEMBLES))
def test_ensembles_stay_in_range_and_keep_constraints(ens):
    for seed, cp in ((0, False), (1, True), (2, True)):
        g, m = _arranged(ens, seed=seed, key="D", scale="minor", counterpoint=cp,
                         counterpoint_species=seed + 1 if cp else 1)
        assert m["instrumentation"]["out_of_range"] == 0
        assert m["constraints"]["instrument_ranges_ok"]
        assert m["constraint_satisfaction"] == 1.0, [k for k, v in m["constraints"].items() if not v]
        rep = g.constraints["arrangement"]
        assert rep["ensemble"] == ENSEMBLES[ens]
        assert g.provenance.engines["arrangement"] == A.ENGINE_VERSION


def test_register_order_follows_ensemble():
    g, _ = _arranged("string_quartet", seed=3)
    assign = g.constraints["arrangement"]["assignment"]
    assert assign["Violin #1"] == "melody" and assign["Cello #4"] == "bass"
    tracks = [(t.name, t.role) for t in g.tracks if t.role != "drums"]
    assert [n for n, _ in tracks] == ["Violin", "Violin", "Viola", "Cello"]
    assert tracks[0][1] == "melody" and tracks[-1][1] == "bass"


def test_counterpoint_keeps_relation_with_melody():
    # trompete nao alcanca a melodia aguda: melodia e contramelodia mudam juntas de oitava (sem dobrar
    # notas isoladas da melodia) e o contraponto continua sem violacoes
    for seed in (1, 10, 26):
        g, m = _arranged("brass_quintet", seed=seed, counterpoint=True, counterpoint_species=2)
        rep = g.constraints["arrangement"]
        assert rep["octave_shifts"]["melody"] == rep["octave_shifts"]["counterpoint"]
        assert rep["folded_notes"]["melody"] == 0 and rep["folded_notes"]["counterpoint"] == 0
        assert m["counterpoint"]["violations"] == 0


def test_texture_follows_tension():
    g, m = _arranged("chamber_orchestra", seed=4)
    rep = g.constraints["arrangement"]
    assert rep["doubling"] and rep["thinned"]["lines"]
    assert m["instrumentation"]["density_tension_correlation"] > 0.5


def test_arrangement_is_deterministic_and_ids_change_only_with_ensemble():
    a = compose(CompositionParams(seed=5, ensemble=ENSEMBLES["wind_quintet"]))
    b = compose(CompositionParams(seed=5, ensemble=ENSEMBLES["wind_quintet"]))
    assert a.id == b.id and [t.model_dump() for t in a.tracks] == [t.model_dump() for t in b.tracks]
    plain = compose(CompositionParams(seed=5))
    assert plain.id != a.id and "ensemble" not in plain.provenance.parameters
    assert "arrangement" not in plain.constraints


def test_unknown_instrument_rejected():
    with pytest.raises(ValueError):
        A.arrange({"melody": []}, ["kazoo"], [], [])


def test_parser_ensemble_presets():
    cases = {"quarteto de cordas em re menor": "string_quartet", "a brass quintet piece": "brass_quintet",
             "trio com piano": "piano_trio", "quinteto de sopros": "wind_quintet",
             "orquestra de camara lenta": "chamber_orchestra"}
    for text, key in cases.items():
        r = parse(text)
        assert r.params.ensemble == ENSEMBLES[key] and r.recognized["ensemble"] == key
        assert not r.params.drums and not r.unsupported
    r = parse("musica com violino, flauta, violoncelo, oboe e piano")
    assert r.params.ensemble == ["violin", "flute", "cello", "oboe", "piano"] and not r.unsupported
    r = parse("piano e violino")  # poucos instrumentos: papeis fixos, como antes
    assert r.params.ensemble is None and r.unsupported
    r = parse("violino, flauta, oboe, piano e orgao")  # orgao fora do catalogo
    assert r.params.ensemble is None and r.unsupported
