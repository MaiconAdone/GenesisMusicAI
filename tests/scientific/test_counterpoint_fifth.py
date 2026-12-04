import random

import pytest

from core.reasoning.nl_parser import parse
from engines.composer.composer import CompositionParams, compose
from engines.counterpoint import fifth as V
from engines.counterpoint import species as S
from engines.critic.metrics import evaluate
from scientific_core.music_theory.scales import Scale

C = Scale(0, "major")
CF = [60, 62, 60]  # C | D | C (8 colcheias por compasso; final na posicao 16)


def _rules(notes, above=True, mode="free", cf=CF, sub=None):
    return {v.rule for v in V.check(cf, notes, C, above, mode, sub=sub)}


def test_flatten_and_rhythm_grammar():
    line = V.flatten([60, 62], [[64, 65, 67]])
    assert line == [60, 60, 64, 64, 65, 65, 67, 67, 62]
    with pytest.raises(ValueError):
        V.flatten([60, 62], [[64, 65]])
    # colcheia isolada no tempo 1 e seminima comecando no 2o oitavo do tempo nao existem
    assert _rules([(0, 1, 67), (1, 1, 69), (2, 2, 71), (4, 4, 72), (8, 8, 74), (16, 8, 72)]) == {"rhythm"}
    assert "rhythm" in _rules([(0, 4, 67), (4, 2, 72), (6, 1, 71), (7, 2, 69), (9, 7, 71), (16, 8, 72)])


def test_hand_checked_strict_examples():
    # acima: G | (C ligado: 7-6 sobre Re) B | C
    above = [(0, 4, 67), (4, 8, 72), (12, 4, 71), (16, 8, 72)]
    assert V.check(CF, above, C, True, "strict") == []
    assert V.suspensions(V.flatten(CF), above, True) == 1
    # abaixo: C | (C ligado: 2-3 sob Re) B | C
    below = [(0, 4, 48), (4, 8, 60), (12, 4, 59), (16, 8, 60)]
    assert V.check(CF, below, C, False, "strict") == []
    assert V.suspensions(V.flatten(CF), below, False) == 1


def test_dissonance_rules():
    # minima dissonante no tempo 3 (Re5 sobre Do4)
    assert "dissonance" in _rules([(0, 4, 67), (4, 4, 74), (8, 4, 69), (12, 4, 71), (16, 8, 72)])
    # colcheia por salto
    assert "eighth_not_by_step" in _rules(
        [(0, 4, 67), (4, 2, 72), (6, 1, 76), (7, 1, 74), (8, 4, 74), (12, 4, 71), (16, 8, 72)])
    # seminima dissonante que sai por salto
    assert "not_passing_tone" in _rules([(0, 4, 67), (4, 2, 72), (6, 2, 74), (8, 4, 69), (12, 4, 71),
                                          (16, 8, 72)])
    # bordadura superior aceita (cantus Do mantido)
    assert _rules([(0, 4, 67), (4, 2, 72), (6, 2, 74), (8, 4, 72), (12, 4, 67), (16, 8, 72)],
                  cf=[60, 60, 60]) == set()
    # minima sustentada enquanto a voz dada muda para Fa (G sobre Fa = 2a)
    assert "held_dissonance" in _rules([(0, 4, 67), (4, 4, 72), (8, 4, 69), (12, 4, 71), (16, 8, 72)],
                                       sub=[[65, 60, 60], [62, 62, 62]])


def test_suspension_rules_and_parallels():
    # retardo que sobe em vez de resolver
    assert "suspension_not_resolved" in _rules([(0, 4, 67), (4, 8, 72), (12, 4, 74), (16, 8, 72)])
    # abaixo so 2-3: 7a ligada sob o cantus (7-8) e proibida
    assert "bad_suspension" in _rules([(0, 4, 48), (4, 8, 52), (12, 4, 50), (16, 8, 48)], above=False)
    # 5as paralelas entre ataques consecutivos (G/C -> A/D)
    assert "parallel_perfect" in _rules([(0, 4, 64), (4, 4, 67), (8, 4, 69), (12, 4, 71), (16, 8, 72)])
    # final fora da tonica / sem sensivel no estrito
    assert "end_not_octave_on_tonic" in _rules([(0, 4, 67), (4, 8, 72), (12, 4, 71), (16, 8, 67)],
                                               mode="strict")


def test_final_against_moving_voice():
    notes = [(0, 4, 67), (4, 8, 72), (12, 4, 71), (16, 8, 72)]
    inner = [[] for _ in range(17)]
    inner[16] = [(64, False, (), 1.0), (69, False, (), 2.0)]  # consonantes com a final
    assert V.check(CF, notes, C, True, "free", inner=inner) == []
    inner[16] = [(71, False, (), 1.0)]  # Si sob Do5: 7a nao tratada
    assert "held_dissonance" in {v.rule for v in V.check(CF, notes, C, True, "free", inner=inner)}
    inner[16] = [(71, True, (), 1.0)]  # passagem da propria voz dada: aceita
    assert V.check(CF, notes, C, True, "free", inner=inner) == []


def test_flatten_by_eighths():
    line = V.flatten([60, 62], [[61, 62, 63, 64, 65, 66, 67]])
    assert line == [60, 61, 62, 63, 64, 65, 66, 67, 62]


@pytest.mark.parametrize("name,tonic", [("major", 0), ("minor", 2), ("phrygian", 4), ("mixolydian", 7)])
def test_strict_fifth_species_always_valid_and_mixed(name, tonic):
    sc = Scale(tonic, name)
    prof = {"halves": 0, "quarters": 0, "eighths": 0, "ties": 0}
    susp = 0
    for seed in range(6):
        rng = random.Random(seed)
        cf = S.generate_cantus(sc, random.Random(seed).randint(8, 12), rng)
        for above in (True, False):
            cp = V.strict_fifth_species(cf, sc, random.Random(seed), above)
            assert cp is not None, (name, seed, above)
            assert V.check(cf, cp, sc, above, "strict") == []
            assert cp[-1][0] == 8 * (len(cf) - 1) and cp[-1][2] % 12 == sc.tonic
            assert len({d for _, d, _ in cp[:-1]}) >= 3  # mistura de valores em cada contraponto
            for k, v in V.rhythm_profile(cp).items():
                prof[k] += v
            susp += V.suspensions(V.flatten(cf), cp, above)
    assert all(v > 0 for v in prof.values()) and susp > 0, prof


def test_strict_fifth_is_deterministic():
    cf = S.generate_cantus(C, 10, random.Random(4))
    assert V.strict_fifth_species(cf, C, random.Random(9)) == V.strict_fifth_species(cf, C, random.Random(9))


@pytest.mark.parametrize("key,scale,mod", [("D", "minor", ("F", "major")), ("C", "major", None)])
def test_fifth_species_countermelody_in_composer(key, scale, mod):
    durs = set()
    for seed in range(6):
        g = compose(CompositionParams(key=key, scale=scale, seed=seed, counterpoint=True,
                                      counterpoint_species=5, modulation=mod))
        m = evaluate(g)
        cp = m["counterpoint"]
        rep = g.constraints["counterpoint"]
        assert m["constraint_satisfaction"] == 1.0, (seed, cp)
        assert cp["species"] == 5 and cp["violations"] == 0 and cp["consonance_ratio"] == 1.0
        assert cp["parallel_perfects_with_bass"] == 0 and cp["all_segments_solved"]
        assert cp["suspensions"] == rep["suspensions"] and cp["rhythm"] == rep["rhythm"]
        track = next(t for t in g.tracks if t.role == "counterpoint")
        durs |= {round(n.duration / 0.95, 3) for n in track.notes}
    assert {0.5, 1.0, 2.0, 4.0} <= durs  # colcheias, seminimas, minimas e sincopas


def test_critic_detects_broken_fifth_species():
    g = compose(CompositionParams(seed=3, counterpoint=True, counterpoint_species=5))
    track = next(t for t in g.tracks if t.role == "counterpoint")
    note = next(n for n in sorted(track.notes, key=lambda n: n.start) if abs(n.duration - 1.9) < 1e-6)
    note.pitch += 6
    assert evaluate(g)["counterpoint"]["violations"] > 0


def test_species_five_ids_and_parser():
    a = compose(CompositionParams(seed=5, counterpoint=True, counterpoint_species=4))
    b = compose(CompositionParams(seed=5, counterpoint=True, counterpoint_species=5))
    assert a.id != b.id and b.provenance.parameters["counterpoint_species"] == 5
    r = parse("Peça em Ré menor com contraponto de 5ª espécie")
    assert r.params.counterpoint and r.params.counterpoint_species == 5 and r.unsupported == []
    assert parse("fifth species countermelody").params.counterpoint_species == 5
    assert parse("Valsa em Lá menor com contraponto florido").params.counterpoint_species == 5
    with pytest.raises(ValueError):
        compose(CompositionParams(counterpoint=True, counterpoint_species=6))
