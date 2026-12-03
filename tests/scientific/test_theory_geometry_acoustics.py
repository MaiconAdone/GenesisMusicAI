import math

import numpy as np
import pytest

from scientific_core.acoustics import signals as S
from scientific_core.geometry import tonal_geometry as G
from scientific_core.music_theory.chords import (
    Chord,
    diatonic_chord,
    guide_tones,
    harmonic_field,
    identify_chord,
    secondary_dominant,
    tritone_substitute,
)
from scientific_core.music_theory.scales import Scale, best_edo_approximation, mode_of


def test_scales_and_modes():
    assert Scale(2, "minor").pitch_classes == (2, 4, 5, 7, 9, 10, 0)
    assert mode_of("major", 1) == (0, 2, 3, 5, 7, 9, 10)  # dorico
    assert mode_of("major", 5) == (0, 2, 3, 5, 7, 8, 10)  # eolio
    s = Scale(0, "major")
    assert s.degree_to_midi(0) == 60 and s.degree_to_midi(7) == 72 and s.degree_to_midi(-1) == 59


def test_edo_approximation_fifth():
    step, err = best_edo_approximation(3 / 2, 12)
    assert step == 7 and math.isclose(err, -1.955, abs_tol=1e-3)
    step53, err53 = best_edo_approximation(3 / 2, 53)
    assert step53 == 31 and abs(err53) < 0.1


def test_harmonic_field_c_major():
    syms = [c.symbol for c in harmonic_field(Scale(0, "major"), sevenths=True)]
    assert syms == ["Cmaj7", "Dm7", "Em7", "Fmaj7", "G7", "Am7", "Bm7b5"]
    assert [c.function for c in harmonic_field(Scale(0, "major"))] == \
        ["I", "ii", "iii", "IV", "V", "vi", "vii"]


def test_harmonic_minor_dominant():
    assert diatonic_chord(Scale(2, "harmonic_minor"), 4, sevenths=True).symbol == "A7"


def test_secondary_and_tritone():
    dm = Chord(2, "min", "ii")
    v_of_ii = secondary_dominant(dm)
    assert v_of_ii.symbol == "A7"
    sub = tritone_substitute(Chord(7, "7", "V7"))
    assert sub.symbol == "C#7"
    # G7 e Db7 compartilham o tritono B/F
    assert set(guide_tones(Chord(7, "7"))) == set(guide_tones(sub))
    with pytest.raises(ValueError):
        tritone_substitute(Chord(0, "maj"))


def test_identify_and_voicing():
    assert identify_chord([4, 7, 0]).symbol == "C"
    assert identify_chord([11, 2, 5, 7]).symbol == "G7"
    assert Chord(0, "maj").voicing(60, inversion=1) == [64, 67, 72]


def test_neo_riemannian():
    C = Chord(0, "maj")
    assert G.P(C).symbol == "Cm" and G.L(C).symbol == "Em" and G.R(C).symbol == "Am"
    for op in (G.P, G.L, G.R):  # involucoes
        assert op(op(C)) == C
    assert G.apply_plr(C, "LR").symbol == "G"  # LR: C -> Em -> G
    # cada operacao move exatamente uma voz
    for op in (G.P, G.L, G.R):
        assert G.voice_leading_distance(list(C.pitch_classes), list(op(C).pitch_classes)) <= 2


def test_circle_and_tonnetz():
    assert G.circle_of_fifths_index(7) == 1 and G.circle_of_fifths_index(5) == 11
    assert G.fifths_distance(0, 6) == 6
    for p in range(12):
        x, y = G.tonnetz_coords(p)
        assert (7 * x + 4 * y) % 12 == p
    x, y = G.chromatic_circle_xy(0)
    assert math.isclose(x, 0, abs_tol=1e-12) and math.isclose(y, 1)


def test_nearest_voicing_is_parsimonious():
    v = G.nearest_voicing([60, 64, 67], (5, 9, 0))  # C -> F
    assert sorted(v) == [60, 65, 69]


def test_additive_fft_and_beats():
    sr = 44100
    x = S.additive([440.0], [1.0], duration=1.0, sr=sr)
    assert abs(S.dominant_frequency(x, sr) - 440.0) < 0.5
    y = S.additive(S.harmonic_series(220, 5), [1, .5, .3, .2, .1], duration=0.5, sr=sr)
    assert abs(S.dominant_frequency(y, sr) - 220.0) < 1.0
    assert S.beat_frequency(440, 443) == 3
    z = S.additive([30000.0], [1.0], duration=0.1, sr=sr)  # acima de Nyquist -> descartada
    assert np.allclose(z, 0)


def test_lissajous_and_stft_and_adsr():
    x, y = S.lissajous(3, 2, math.pi / 2, n=100)
    assert x.shape == y.shape == (100,) and np.max(np.abs(x)) <= 1
    spec = S.stft(np.zeros(8192))
    assert spec.shape[1] == 1025
    env = S.adsr(1000, 1000, 0.1, 0.1, 0.5, 0.1)
    assert env[0] == 0 and env[-1] == 0 and np.isclose(env[500], 0.5)
