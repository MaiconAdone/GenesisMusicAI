import math

import pytest

from scientific_core.mathematics import pitch as P


def test_midi_freq_reference_points():
    assert P.midi_to_freq(69) == 440.0
    assert math.isclose(P.midi_to_freq(60), 261.6255653005986, rel_tol=1e-12)
    assert math.isclose(P.midi_to_freq(81), 880.0)
    for n in range(128):
        assert math.isclose(P.freq_to_midi(P.midi_to_freq(n)), n, abs_tol=1e-9)


def test_freq_to_midi_rejects_nonpositive():
    with pytest.raises(ValueError):
        P.freq_to_midi(0)


def test_edo_and_cents():
    assert math.isclose(P.edo_freq(24, 24, 100.0), 200.0)
    assert math.isclose(P.cents(440, 880), 1200.0)
    assert math.isclose(P.edo_freq(1, 24, 440.0) / 440.0, 2 ** (1 / 24))


def test_pc_operations():
    assert P.pc(61) == 1
    assert P.transpose(11, 3) == 2
    assert P.invert(4, 0) == 8 and P.invert(4, 2) == 0
    assert P.fifth_up(0) == 7
    assert P.tritone_sub_root(7) == 1  # G7 -> Db7
    # 12 quintas percorrem todas as classes
    x, seen = 0, set()
    for _ in range(12):
        seen.add(x)
        x = P.fifth_up(x)
    assert seen == set(range(12)) and x == 0


def test_note_names():
    assert P.note_name(60) == "C4"
    assert P.name_to_pc("Bb") == 10 and P.name_to_pc("f#") == 6
    with pytest.raises(ValueError):
        P.name_to_pc("H")


def test_set_theory():
    assert P.interval_vector([0, 4, 7]) == (0, 0, 1, 1, 1, 0)
    assert P.interval_vector(range(12)) == (12, 12, 12, 12, 12, 6)
    assert P.prime_form([0, 4, 7]) == (0, 3, 7)  # maior e menor sao a mesma classe TnI
    assert P.prime_form([0, 3, 7]) == (0, 3, 7)
    assert P.prime_form([2, 6, 9, 0]) == (0, 2, 5, 8)  # D7 (dominante = 4-27 forma prima 0258)
    assert P.normal_form([7, 0, 4]) == (0, 4, 7)


def test_symmetries():
    assert P.transpositional_symmetries([0, 4, 8]) == [0, 4, 8]
    assert P.transpositional_symmetries([0, 3, 6, 9]) == [0, 3, 6, 9]
    assert P.transpositional_symmetries([0, 4, 7]) == [0]
    assert len(P.transpositional_symmetries(range(0, 12, 2))) == 6
    assert P.inversional_symmetries([0, 4, 7]) == []  # inversao leva maior em menor
    assert P.inversional_symmetries([0, 7]) == [7]
    assert P.inversional_symmetries([0, 3, 6, 9]) == [0, 3, 6, 9]
