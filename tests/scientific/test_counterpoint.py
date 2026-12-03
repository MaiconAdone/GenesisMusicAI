import random

import pytest

from core.reasoning.nl_parser import parse
from engines.composer.composer import CompositionParams, compose
from engines.counterpoint import species as S
from engines.critic.metrics import evaluate
from scientific_core.music_theory.scales import Scale

C = Scale(0, "major")


def test_motion_classification():
    assert S.motion(60, 62, 48, 46) == "contrary"
    assert S.motion(60, 62, 48, 50) == "parallel"
    assert S.motion(60, 64, 48, 50) == "similar"
    assert S.motion(60, 60, 48, 50) == "oblique"


def test_checker_detects_classic_errors():
    cf = [60, 62, 64, 62, 60]
    # quintas paralelas (G-A sobre C-D) e dissonancia (7a)
    assert "parallel_perfect" in {v.rule for v in S.check_pair(cf, [67, 69, 71, 69, 72], C, mode="free")}
    assert "dissonance" in {v.rule for v in S.check_pair(cf, [72, 72, 74, 71, 72], C, mode="free")}
    # cruzamento de vozes
    assert "voice_crossing" in {v.rule for v in S.check_pair(cf, [72, 59, 67, 71, 72], C, mode="free")}
    # salto proibido (tritono) e falta de clausula vera
    rules = {v.rule for v in S.check_pair(cf, [72, 71, 67, 65, 72], C, mode="strict")}
    assert "forbidden_leap" in rules or "no_clausula_vera" in rules


def test_textbook_example_is_valid():
    cf = [60, 62, 65, 64, 62, 60]          # C D F E D C
    cp = [72, 69, 69, 67, 71, 72]          # C A A G B C (acima)
    rules = {v.rule for v in S.check_pair(cf, cp, C, above=True, mode="strict")}
    assert rules == {"repeated_note"}       # o verificador estrito proibe nota repetida
    cp2 = [72, 69, 74, 72, 71, 72]         # C A D C B C
    assert S.check_pair(cf, cp2, C, above=True, mode="strict") == []


@pytest.mark.parametrize("name,tonic", [("major", 0), ("minor", 2), ("dorian", 2), ("mixolydian", 7),
                                        ("harmonic_minor", 9), ("major", 10)])
def test_strict_generation_always_valid(name, tonic):
    sc = Scale(tonic, name)
    for seed in range(30):
        rng = random.Random(seed)
        cf = S.generate_cantus(sc, random.Random(seed).randint(8, 14), rng)
        assert S.check_cantus(cf, sc) == []
        for above in (True, False):
            cp = S.strict_counterpoint(cf, sc, rng, above)
            assert cp is not None, (name, seed, above)
            assert S.check_pair(cf, cp, sc, above, "strict") == []
            assert cp[-2] % 12 == (sc.tonic + 11) % 12 and cp[-1] % 12 == sc.tonic


def test_strict_is_deterministic():
    cf = S.generate_cantus(C, 10, random.Random(4))
    assert S.strict_counterpoint(cf, C, random.Random(9)) == S.strict_counterpoint(cf, C, random.Random(9))


def test_avoid_parallels_with_other_voice():
    cf = [72, 74, 76, 77, 76, 74, 72]
    bass = [48, 50, 52, 53, 52, 50, 48]
    cp = S.beam_counterpoint(cf, C, random.Random(0), above=False, mode="free", low=55, high=69,
                             avoid_parallels_with=[bass])
    assert cp is not None
    for i in range(1, len(cp)):
        par = (cp[i - 1] - bass[i - 1]) % 12 == (cp[i] - bass[i]) % 12 in S.PERFECT
        assert not (par and (cp[i] - cp[i - 1]) * (bass[i] - bass[i - 1]) > 0)


@pytest.mark.parametrize("key,scale,mod", [("D", "minor", ("F", "major")), ("C", "major", None),
                                           ("A", "harmonic_minor", ("E", "minor")), ("Bb", "dorian", None)])
def test_countermelody_in_composer(key, scale, mod):
    for seed in range(15):
        g = compose(CompositionParams(key=key, scale=scale, seed=seed, counterpoint=True, modulation=mod))
        m = evaluate(g)
        assert m["constraint_satisfaction"] == 1.0, (seed, m["counterpoint"])
        cp = m["counterpoint"]
        assert cp["violations"] == 0 and cp["consonance_ratio"] == 1.0
        assert cp["parallel_perfects_with_bass"] == 0
        assert cp["notes"] >= 40


def test_counterpoint_does_not_change_other_layers():
    a = compose(CompositionParams(seed=5))
    b = compose(CompositionParams(seed=5, counterpoint=True))
    for ta, tb in zip(a.tracks, [t for t in b.tracks if t.role != "counterpoint"]):
        assert [n.pitch for n in ta.notes] == [n.pitch for n in tb.notes]


def test_parser_counterpoint_and_extra_instrument():
    r = parse("Peça em Sol maior com flauta, violão, contrabaixo e clarinete, com contramelodia")
    assert r.params.counterpoint is True and r.unsupported == []
    assert r.params.instruments["counterpoint"].name == "Clarinet"
