import random
from collections import Counter

import pytest

from engines.harmonic import progression as H
from engines.melody import motif as M
from engines.rhythm.rhythm import euclidean, inter_onset_intervals, onsets, polyrhythm
from scientific_core.music_theory.chords import Chord
from scientific_core.music_theory.scales import Scale


@pytest.mark.parametrize("k,n,iois", [
    (3, 8, [3, 3, 2]),        # tresillo
    (5, 8, [2, 1, 2, 1, 2]),  # cinquillo
    (2, 5, [2, 3]),
    (7, 16, [3, 2, 2, 3, 2, 2, 2]),
])
def test_euclidean_ioi_multiset(k, n, iois):
    p = euclidean(k, n)
    assert len(p) == n and sum(p) == k and p[0] == 1
    assert Counter(inter_onset_intervals(p)) == Counter(iois)


def test_euclidean_tresillo_exact_and_rotation():
    assert euclidean(3, 8) == [1, 0, 0, 1, 0, 0, 1, 0]
    assert onsets(euclidean(2, 16, rotation=4)) == [4, 12]
    with pytest.raises(ValueError):
        euclidean(5, 3)


def test_polyrhythm_lcm():
    grid, a, b = polyrhythm(3, 2)
    assert grid == 6 and onsets(a) == [0, 2, 4] and onsets(b) == [0, 3]


def test_motif_transformations():
    m = M.Motif((0, 2, 1, 4), (1, 1, 1, 1))
    assert M.inversion(m).degrees == (0, -2, -1, -4)
    assert M.retrograde(m).degrees == (4, 1, 2, 0)
    assert M.transpose(m, 2).degrees == (2, 4, 3, 6)
    assert M.augmentation(m).length == 8
    rv = M.rhythmic_variation(m, random.Random(0))
    assert rv.length == m.length and len(rv.degrees) == 5


def test_generated_motif_fills_bar():
    rng = random.Random(1)
    for _ in range(50):
        assert M.generate_motif(rng).length == 4.0


def test_realize_strong_beats_are_chord_tones():
    rng = random.Random(3)
    sc, ch = Scale(2, "minor"), Chord(2, "min")
    for _ in range(30):
        notes = M.realize(M.generate_motif(rng), sc, ch, 0.0, rng.randint(0, 6), 72, 62, 86)
        for pitch, _, _, strong in notes:
            assert 62 <= pitch <= 86
            if strong:
                assert pitch % 12 in ch.pitch_classes


def test_progression_cadence_and_determinism():
    sc = Scale(0, "major")
    a = H.functional_progression(sc, 8, random.Random(7))
    b = H.functional_progression(sc, 8, random.Random(7))
    assert a == b
    assert a[-1].root == 0 and a[-2].symbol == "G7"


def test_minor_dominant_has_leading_tone():
    prog = H.functional_progression(Scale(2, "minor"), 4, random.Random(0))
    assert prog[-2].symbol == "A7"  # C# sensivel da escala harmonica


def test_tritone_sub_only_on_resolving_dominants():
    chords = [Chord(2, "min7", "ii"), Chord(7, "7", "V"), Chord(0, "maj7", "I"), Chord(9, "7", "x"),
              Chord(0, "maj7", "I")]
    out = H.contextual_tritone_subs(chords, random.Random(0), prob=1.0)
    assert out[1].symbol == "C#7"
    assert out[3] == chords[3]  # A7 -> C nao resolve por quinta: preservado


def test_secondary_dominants_target_next_chord():
    prog = H.functional_progression(Scale(0, "major"), 16, random.Random(11))
    out = H.add_secondary_dominants(prog, random.Random(5), prob=1.0)
    assert out[0] == prog[0]
    for i, ch in enumerate(out):
        if "secondary_dominant" in ch.tags:
            assert (ch.root - out[i + 1].root) % 12 == 7 and ch.quality == "7"
