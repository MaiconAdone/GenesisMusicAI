import random
from dataclasses import asdict

import pytest

from core.memory.store import gmr_fingerprint
from core.reasoning.nl_parser import parse
from engines.composer.composer import CompositionParams, compose, params_from_dict
from engines.counterpoint import second as T
from engines.counterpoint import species as S
from engines.critic.metrics import evaluate
from scientific_core.music_theory.scales import Scale

C = Scale(0, "major")
CF = [60, 62, 65, 64, 62, 60]  # C D F E D C


def _rules(cp, cf=CF, above=True, mode="strict", **kw):
    return {v.rule for v in T.check_second_species(cf, cp, C, above, mode, **kw)}


def test_flatten_and_length():
    assert T.flatten([60, 62, 64]) == [60, 60, 62, 62, 64]
    assert T.flatten([60, 62, 64], [61, 63]) == [60, 61, 62, 63, 64]
    with pytest.raises(ValueError):
        T.flatten([60, 62], [61, 63])
    assert _rules([72, 71]) == {"length"}


def test_hand_checked_example_and_errors():
    cf = [60, 62, 60]  # C D C -> linha [C C D D C]
    good = [72, 71, 69, 71, 72]  # C B(passagem) A | B | C (acima)
    assert _rules(good, cf=cf) == set()
    assert _rules(good, cf=cf, mode="free") == set()
    assert _rules([72, 72, 69, 71, 72], cf=cf) == {"repeated_note"}
    # 2a (D sobre C) no tempo fraco chegando por salto
    assert {"dissonance_not_by_step", "not_passing_tone"} <= _rules([67, 74, 69, 71, 72], cf=cf)
    # bordadura dissonante (sobe e volta) nao e nota de passagem
    assert "not_passing_tone" in _rules([72, 74, 72, 71, 72], cf=cf, mode="free")
    # tempo forte dissonante
    assert "dissonance" in _rules([72, 71, 76, 71, 72], cf=cf, mode="free")
    # sem clausula vera / fim fora da tonica no modo estrito
    assert {"no_clausula_vera"} <= _rules([72, 71, 69, 74, 72], cf=cf)

def test_parallels_between_downbeats_and_consecutive():
    cf = [60, 62, 64]
    # 5as em tempos fortes consecutivos (G -> A sobre C -> D) mesmo com nota no meio
    assert "parallel_perfect_downbeats" in _rules([67, 71, 69, 67, 76], cf=cf, mode="free")
    # 8a no tempo fraco seguida de 8a no tempo forte, mesmo sentido
    assert "parallel_perfect" in _rules([64, 72, 74, 69, 76], cf=cf, mode="free")


@pytest.mark.parametrize("name,tonic", [("major", 0), ("minor", 2), ("dorian", 2), ("mixolydian", 7),
                                        ("harmonic_minor", 9), ("major", 10), ("phrygian", 4)])
def test_strict_generation_always_valid(name, tonic):
    sc = Scale(tonic, name)
    for seed in range(25):
        rng = random.Random(seed)
        cf = S.generate_cantus(sc, random.Random(seed).randint(8, 14), rng)
        for above in (True, False):
            cp = T.strict_second_species(cf, sc, rng, above)
            assert cp is not None, (name, seed, above)
            assert len(cp) == 2 * len(cf) - 1
            assert T.check_second_species(cf, cp, sc, above, "strict") == []
            assert cp[-2] % 12 == (sc.tonic + 11) % 12 and cp[-1] % 12 == sc.tonic
            line = T.flatten(cf)
            for j in range(0, len(cp), 2):  # todos os tempos fortes consonantes
                assert S.harmonic_interval(*((cp[j], line[j]) if above else (line[j], cp[j]))) in S.CONSONANT


def test_strict_produces_passing_tones_somewhere():
    n = 0
    for seed in range(20):
        cf = S.generate_cantus(C, 10, random.Random(seed))
        cp = T.strict_second_species(cf, C, random.Random(seed), above=True)
        line = T.flatten(cf)
        n += sum(S.harmonic_interval(cp[j], line[j]) not in S.CONSONANT for j in range(1, len(cp), 2))
    assert n > 0  # o motor usa de fato a dissonancia de passagem (nao so consonancias)


def test_strict_is_deterministic():
    cf = S.generate_cantus(C, 10, random.Random(4))
    assert T.strict_second_species(cf, C, random.Random(9)) == T.strict_second_species(cf, C, random.Random(9))


@pytest.mark.parametrize("key,scale,mod", [("D", "minor", ("F", "major")), ("C", "major", None),
                                           ("A", "harmonic_minor", ("E", "minor")), ("Bb", "dorian", None)])
def test_second_species_countermelody_in_composer(key, scale, mod):
    for seed in range(15):
        g = compose(CompositionParams(key=key, scale=scale, seed=seed, counterpoint=True,
                                      counterpoint_species=2, modulation=mod))
        m = evaluate(g)
        cp = m["counterpoint"]
        assert m["constraint_satisfaction"] == 1.0, (seed, cp)
        assert cp["species"] == 2 and cp["violations"] == 0 and cp["consonance_ratio"] == 1.0
        assert cp["parallel_perfects_with_bass"] == 0 and cp["all_segments_solved"]
        assert cp["notes"] >= 80
        track = next(t for t in g.tracks if t.role == "counterpoint")
        assert any(abs(n.duration - 0.95) < 1e-6 for n in track.notes)  # seminimas


def test_critic_detects_broken_second_species():
    g = compose(CompositionParams(seed=3, counterpoint=True, counterpoint_species=2))
    track = next(t for t in g.tracks if t.role == "counterpoint")
    notes = sorted(track.notes, key=lambda n: n.start)
    weak = next(n for n in notes if abs(n.start % 2 - 1.0) < 1e-6)
    weak.pitch += 6  # tempo fraco por tritono: salto proibido e/ou dissonancia sem grau conjunto
    assert evaluate(g)["counterpoint"]["violations"] > 0


def test_species_two_keeps_other_layers_and_ids():
    a = compose(CompositionParams(seed=5, counterpoint=True))
    b = compose(CompositionParams(seed=5, counterpoint=True, counterpoint_species=2))
    assert a.id != b.id
    for ta, tb in zip(a.tracks, b.tracks):
        if ta.role != "counterpoint":
            assert [n.pitch for n in ta.notes] == [n.pitch for n in tb.notes]
    # 1a especie: parametro omitido (impressoes digitais antigas estaveis); roundtrip exato
    assert "counterpoint_species" not in a.provenance.parameters
    assert b.provenance.parameters["counterpoint_species"] == 2
    rb = compose(params_from_dict(b.provenance.parameters))
    assert gmr_fingerprint(rb) == gmr_fingerprint(b)
    assert asdict(params_from_dict(a.provenance.parameters))["counterpoint_species"] == 1


def test_invalid_species_rejected():
    with pytest.raises(ValueError):
        compose(CompositionParams(counterpoint=True, counterpoint_species=5))


def test_parser_second_species():
    r = parse("Peça em Ré menor com contraponto de 2ª espécie")
    assert r.params.counterpoint and r.params.counterpoint_species == 2 and r.unsupported == []
    assert parse("countermelody in second species").params.counterpoint_species == 2
    assert parse("com contramelodia").params.counterpoint_species == 1
    assert parse("peça em 2a especie sem contraponto").params.counterpoint is False
