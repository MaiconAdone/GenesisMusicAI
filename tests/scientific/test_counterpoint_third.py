import random

import pytest

from core.reasoning.nl_parser import parse
from engines.composer.composer import CompositionParams, compose
from engines.counterpoint import florid as F
from engines.counterpoint import species as S
from engines.critic.metrics import evaluate
from scientific_core.music_theory.scales import Scale

C = Scale(0, "major")
CF = [60, 62, 60]  # C D C -> linha de 9 posicoes (4 contra 1)


def _rules(cp, per=4, mode="strict", cf=CF):
    return {v.rule for v in F.check(cf, cp, C, per, above=True, mode=mode)}


def test_flatten_per4():
    assert F.flatten(CF, 4) == [60, 60, 60, 60, 62, 62, 62, 62, 60]
    assert F.flatten([60, 62], 4, [[61, 63, 64]]) == [60, 61, 63, 64, 62]
    with pytest.raises(ValueError):
        F.flatten([60, 62], 4, [[61]])
    assert _rules([72, 71, 72]) == {"length"}


def test_hand_checked_passing_neighbor_cambiata():
    # C B(passagem) A G | F G(passagem) A B | C
    assert _rules([72, 71, 69, 67, 65, 67, 69, 71, 72]) == set()
    # bordadura superior: C D(dissonante) C
    assert _rules([72, 74, 72, 67, 65, 67, 69, 71, 72]) == set()
    # cambiata: C B(diss., desce por grau) G(salto de 3a para baixo) A(sobe por grau)
    assert _rules([72, 71, 67, 69, 65, 67, 69, 71, 72]) == set()


def test_ornaments_are_species_specific():
    # a mesma bordadura dissonante e proibida na 2a especie (so passagem)
    assert "not_passing_tone" in _rules([72, 74, 72, 71, 72], per=2, mode="free")
    # cambiata nao resolvida (depois do salto de 3a precisa subir por grau)
    assert "cambiata_not_resolved" in _rules([72, 71, 67, 65, 65, 67, 69, 71, 72], mode="free")
    # dissonancia que salta para cima nao e passagem, bordadura nem cambiata
    assert "not_passing_tone" in _rules([72, 71, 74, 72, 65, 67, 69, 71, 72], mode="free")
    # dissonancia de 2o tempo que salta 3a para baixo sem ter chegado descendo nao e cambiata
    assert "not_passing_tone" in _rules([69, 71, 67, 69, 65, 67, 69, 71, 72], mode="free")


def test_downbeat_parallels_across_group():
    # 5as entre tempos fortes consecutivos (G/C -> A/D), mesmo com 3 notas no meio
    assert "parallel_perfect_downbeats" in _rules([67, 69, 71, 72, 69, 71, 72, 74, 72], mode="free")


@pytest.mark.parametrize("name,tonic", [("major", 0), ("minor", 2), ("harmonic_minor", 9), ("phrygian", 4)])
def test_strict_third_species_always_valid(name, tonic):
    sc = Scale(tonic, name)
    for seed in range(6):
        rng = random.Random(seed)
        cf = S.generate_cantus(sc, random.Random(seed).randint(8, 12), rng)
        for above in (True, False):
            cp = F.strict(cf, sc, rng, 4, above)
            assert cp is not None, (name, seed, above)
            assert len(cp) == 4 * (len(cf) - 1) + 1
            assert F.check(cf, cp, sc, 4, above, "strict") == []
            assert cp[-2] % 12 == (sc.tonic + 11) % 12 and cp[-1] % 12 == sc.tonic


def test_strict_third_species_uses_ornaments_and_is_deterministic():
    neighbors = 0
    for seed in range(10):
        cf = S.generate_cantus(C, 10, random.Random(seed))
        cp = F.strict(cf, C, random.Random(seed), 4)
        assert cp == F.strict(cf, C, random.Random(seed), 4)
        line = F.flatten(cf, 4)
        for k in range(1, len(cp) - 1):
            if k % 4 and F.needs_resolution(line, cp, k, True, None):
                neighbors += cp[k + 1] == cp[k - 1]
    assert neighbors > 0


@pytest.mark.parametrize("key,scale,mod", [("D", "minor", ("F", "major")), ("A", "harmonic_minor", ("E", "minor"))])
def test_third_species_countermelody_in_composer(key, scale, mod):
    for seed in range(8):
        g = compose(CompositionParams(key=key, scale=scale, seed=seed, counterpoint=True,
                                      counterpoint_species=3, modulation=mod))
        m = evaluate(g)
        cp = m["counterpoint"]
        assert m["constraint_satisfaction"] == 1.0, (seed, cp)
        assert cp["species"] == 3 and cp["violations"] == 0 and cp["consonance_ratio"] == 1.0
        assert cp["parallel_perfects_with_bass"] == 0 and cp["all_segments_solved"]
        assert set(cp["weak_dissonances"]) == {"passing", "neighbor", "cambiata"}
        track = next(t for t in g.tracks if t.role == "counterpoint")
        starts = sorted(n.start for n in track.notes)
        assert cp["notes"] >= 60 and all(abs(s - round(s)) < 1e-6 for s in starts)  # seminimas


def test_critic_detects_broken_third_species():
    g = compose(CompositionParams(seed=3, counterpoint=True, counterpoint_species=3))
    track = next(t for t in g.tracks if t.role == "counterpoint")
    note = next(n for n in sorted(track.notes, key=lambda n: n.start) if abs(n.start % 4 - 2.0) < 1e-6)
    note.pitch += 6
    assert evaluate(g)["counterpoint"]["violations"] > 0


def test_species_three_ids_and_parser():
    a = compose(CompositionParams(seed=5, counterpoint=True, counterpoint_species=2))
    b = compose(CompositionParams(seed=5, counterpoint=True, counterpoint_species=3))
    assert a.id != b.id and b.provenance.parameters["counterpoint_species"] == 3
    r = parse("Peça em Lá menor com contraponto de 3ª espécie")
    assert r.params.counterpoint and r.params.counterpoint_species == 3 and r.unsupported == []
    assert parse("third species countermelody").params.counterpoint_species == 3
