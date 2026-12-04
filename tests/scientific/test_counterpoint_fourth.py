import random

import pytest

from core.reasoning.nl_parser import parse
from engines.composer.composer import CompositionParams, compose
from engines.counterpoint import fourth as Q
from engines.counterpoint import species as S
from engines.critic.metrics import evaluate
from scientific_core.music_theory.scales import Scale

C = Scale(0, "major")
CF = [60, 62, 60]  # C D C -> linha [C C D D C]


def _rules(cp, above=True, mode="strict", cf=CF):
    return {v.rule for v in Q.check(cf, cp, C, above, mode)}


def test_hand_checked_suspensions():
    # acima: G | C~C (7-6 sobre Re) B | C
    assert _rules([67, 72, 72, 71, 72]) == set()
    assert Q.suspensions(CF, [67, 72, 72, 71, 72], above=True) == 1
    # abaixo: C | C~C (2-3 sob Re) B | C
    assert _rules([48, 60, 60, 59, 60], above=False) == set()
    assert Q.suspensions(CF, [48, 60, 60, 59, 60], above=False) == 1


def test_suspension_rules():
    # tritono ligado nao e retardo classico
    assert "bad_suspension" in _rules([67, 68, 68, 67, 72], mode="free")
    # abaixo so 2-3: a 7a ligada sob o cantus (7-8) e proibida
    assert "bad_suspension" in _rules([48, 52, 52, 50, 48], above=False, mode="free")
    # retardo que sobe em vez de resolver por grau descendente
    assert "suspension_not_resolved" in _rules([67, 72, 72, 74, 72], mode="free")
    # ataque dissonante no tempo fraco
    assert "dissonance" in _rules([67, 74, 74, 71, 72], mode="free")


def test_syncopation_and_parallels():
    cf = [60, 62, 64, 62, 60]
    assert Q.max_broken(9) == 2
    assert "too_many_broken_syncopations" in _rules([67, 64, 65, 67, 69, 67, 65, 71, 72], cf=cf)
    # 5as em ataques fracos consecutivos (G/C -> A/D)
    assert "parallel_perfect_offbeats" in _rules([64, 67, 67, 69, 72], cf=[60, 62, 64], mode="free")


def test_phrygian_cadence_uses_subtonic():
    e = Scale(4, "phrygian")
    assert Q.cadence_note([64, 64, 65, 65, 64], e) == 2  # Fa-Mi no cantus -> Re no contraponto
    assert Q.cadence_note([60, 60, 62, 62, 60], C) == 11
    for seed in range(4):
        rng = random.Random(seed)
        cf = S.generate_cantus(e, 10, rng)
        for above in (True, False):
            cp = Q.strict_fourth_species(cf, e, rng, above)
            assert cp is not None and cp[-2] % 12 == 2 and Q.check(cf, cp, e, above, "strict") == []


@pytest.mark.parametrize("name,tonic", [("major", 0), ("minor", 2), ("harmonic_minor", 9), ("mixolydian", 7)])
def test_strict_fourth_species_always_valid(name, tonic):
    sc = Scale(tonic, name)
    ties = slots = susp = 0
    for seed in range(8):
        rng = random.Random(seed)
        cf = S.generate_cantus(sc, random.Random(seed).randint(8, 13), rng)
        for above in (True, False):
            cp = Q.strict_fourth_species(cf, sc, rng, above)
            assert cp is not None, (name, seed, above)
            assert len(cp) == 2 * len(cf) - 1
            assert Q.check(cf, cp, sc, above, "strict") == []
            assert cp[-2] % 12 == (sc.tonic + 11) % 12 and cp[-1] % 12 == sc.tonic
            ties += sum(Q.is_tied(cp, k, len(cp)) for k in range(2, len(cp) - 1, 2))
            slots += len(cf) - 2
            susp += Q.suspensions(cf, cp, above)
    assert ties / slots >= 0.7 and susp > 0  # a especie e de fato sincopada, com retardos


def test_strict_fourth_is_deterministic():
    cf = S.generate_cantus(C, 10, random.Random(4))
    assert Q.strict_fourth_species(cf, C, random.Random(9)) == Q.strict_fourth_species(cf, C, random.Random(9))


@pytest.mark.parametrize("key,scale,mod", [("D", "minor", ("F", "major")), ("C", "major", None)])
def test_fourth_species_countermelody_in_composer(key, scale, mod):
    for seed in range(8):
        g = compose(CompositionParams(key=key, scale=scale, seed=seed, counterpoint=True,
                                      counterpoint_species=4, modulation=mod))
        m = evaluate(g)
        cp = m["counterpoint"]
        assert m["constraint_satisfaction"] == 1.0, (seed, cp)
        assert cp["species"] == 4 and cp["violations"] == 0 and cp["consonance_ratio"] == 1.0
        assert cp["parallel_perfects_with_bass"] == 0 and cp["all_segments_solved"]
        assert cp["suspensions"] == g.constraints["counterpoint"]["suspensions"]
        assert cp["tie_ratio"] >= 0.4
        track = next(t for t in g.tracks if t.role == "counterpoint")
        tied = [n for n in track.notes if abs(n.duration - 1.9) < 1e-6 and abs(n.start % 2 - 1.0) < 1e-6]
        assert len(tied) >= 10  # ataques fracos ligados ao tempo forte = notas de 2 tempos


def test_critic_detects_broken_fourth_species():
    g = compose(CompositionParams(seed=3, counterpoint=True, counterpoint_species=4))
    track = next(t for t in g.tracks if t.role == "counterpoint")
    note = next(n for n in sorted(track.notes, key=lambda n: n.start)
                if abs(n.duration - 1.9) < 1e-6 and abs(n.start % 2 - 1.0) < 1e-6)
    note.pitch += 6
    assert evaluate(g)["counterpoint"]["violations"] > 0


def test_species_four_ids_and_parser():
    a = compose(CompositionParams(seed=5, counterpoint=True, counterpoint_species=2))
    b = compose(CompositionParams(seed=5, counterpoint=True, counterpoint_species=4))
    assert a.id != b.id and b.provenance.parameters["counterpoint_species"] == 4
    r = parse("Peça em Ré menor com contraponto de 4ª espécie")
    assert r.params.counterpoint and r.params.counterpoint_species == 4 and r.unsupported == []
    assert parse("fourth species countermelody").params.counterpoint_species == 4
    with pytest.raises(ValueError):
        compose(CompositionParams(counterpoint=True, counterpoint_species=6))
