import random

import pytest

from engines.composer.composer import CompositionParams, compose
from engines.critic.metrics import evaluate
from engines.tonal_navigation.modulation import key_distance, pivot_chords, plan_modulation
from engines.transformation.reharm import plr_reharmonize, to_triad
from scientific_core.geometry.tonal_geometry import voice_leading_distance
from scientific_core.music_theory.chords import Chord
from scientific_core.music_theory.scales import Scale


def test_pivot_relative_keys_prefers_predominant():
    pivots = pivot_chords(Scale(2, "minor"), Scale(5, "major"))
    assert pivots[0].chord.symbol == "Gm" and pivots[0].function_old == "iv" and pivots[0].function_new == "ii"
    assert {p.chord.symbol for p in pivots} >= {"Gm", "Dm", "F", "Am"}


def test_plan_pivot_and_direct():
    plan, kind = plan_modulation(Scale(0, "major"), Scale(7, "major"))  # C -> G
    assert kind == "pivot" and plan[-1].symbol == "D7" and "pivot" in plan[0].tags
    plan, kind = plan_modulation(Scale(0, "major"), Scale(6, "major"))  # C -> F#: sem pivo
    assert kind == "direct" and [c.symbol for c in plan] == ["C#7"]


def test_key_distance():
    assert key_distance(Scale(2, "minor"), Scale(5, "major")) == {"common_tones": 7, "fifths": 0}
    assert key_distance(Scale(0, "major"), Scale(7, "major")) == {"common_tones": 6, "fifths": 1}
    assert key_distance(Scale(0, "major"), Scale(6, "major"))["fifths"] == 6


def test_plr_reharm_preserves_frame_and_parsimony():
    chords = [Chord(0, "maj", "I"), Chord(9, "min7", "vi"), Chord(5, "maj7", "IV"),
              Chord(2, "min", "ii"), Chord(7, "7", "V"), Chord(0, "maj", "I")]
    out = plr_reharmonize(chords, random.Random(1), prob=1.0)
    assert out[0] == chords[0] and out[-2:] == chords[-2:]
    for old, new in zip(chords[1:4], out[1:4]):
        assert "plr" in new.tags
        # P, L e R movem uma unica voz (<= 2 semitons) em relacao a triade original
        assert voice_leading_distance(list(to_triad(old).pitch_classes), list(new.pitch_classes)) <= 2


@pytest.mark.parametrize("home,target", [(("D", "minor"), ("F", "major")), (("C", "major"), ("G", "major")),
                                         (("C", "major"), ("A", "minor")), (("A", "minor"), ("E", "minor")),
                                         (("C", "major"), ("F#", "major")), (("Eb", "major"), ("C", "minor"))])
def test_modulation_established_over_seeds(home, target):
    for seed in range(8):
        g = compose(CompositionParams(key=home[0], scale=home[1], modulation=target, seed=seed))
        m = evaluate(g)
        assert m["constraint_satisfaction"] == 1.0, (seed, m["modulation"])
        assert len(g.key_regions) == 3 and g.key_regions[2].modulation == "return"
        assert m["melody"]["chord_tone_ratio_strong_beats"] == 1.0
        assert m["melody"]["in_scale_ratio"] >= 0.8
        assert sum(r.bars for r in g.key_regions) == sum(s.bars for s in g.sections)


def test_no_modulation_single_region():
    g = compose(CompositionParams(seed=3))
    assert [r.key_name for r in g.key_regions] == ["D minor"]
    assert "modulation_ok" not in evaluate(g)["constraints"]
