import math
import random

import pytest

from core.data.pop909 import (
    DEFAULT_ROOT,
    ChordSeg,
    KeySeg,
    MelNote,
    Song,
    load_song,
    note_pc,
    parse_chord,
    split_ids,
)
from engines.composer.composer import CompositionParams, compose
from engines.harmonic.progression import functional_progression
from engines.probabilistic import learned
from engines.probabilistic.corpus_tokens import (
    harmony_sequences,
    melody_sequences,
    quantize_duration,
)
from engines.probabilistic.markov import MarkovChain, cross_entropy, perplexity, tune_alpha
from scientific_core.music_theory.scales import Scale

# --- cadeia de Markov -------------------------------------------------------------------------


def test_lidstone_probabilities_by_hand():
    m = MarkovChain(1, "abc", alpha=1.0).fit(["aab", "ab"])
    # contexto 'a': a→a 1, a→b 2  → (1+1)/(3+3), (2+1)/6, (0+1)/6
    assert m.prob("a", "a") == pytest.approx(2 / 6)
    assert m.prob("a", "b") == pytest.approx(3 / 6)
    assert m.prob("a", "c") == pytest.approx(1 / 6)
    assert m.prob("c", "a") == pytest.approx(1 / 3)  # contexto nunca visto → uniforme
    assert m.n_transitions() == 3


@pytest.mark.parametrize("order", [0, 1, 2])
def test_distribution_sums_to_one(order):
    m = MarkovChain(order, range(5), alpha=0.01).fit([[0, 1, 2, 3, 4, 0, 1], [2, 2, 2]])
    assert sum(m.distribution([0, 1]).values()) == pytest.approx(1.0)


def test_out_of_vocabulary_and_bad_params():
    with pytest.raises(ValueError):
        MarkovChain(1, "ab").fit(["abz"])
    with pytest.raises(ValueError):
        MarkovChain(-1, "ab")
    with pytest.raises(ValueError):
        MarkovChain(1, "ab", alpha=0)


def test_uniform_cross_entropy_is_log2_vocab():
    h, n = cross_entropy(lambda c, t: 1 / 8, [list(range(8)) * 3], order=2)
    assert h == pytest.approx(3.0) and n == 22


def test_learned_beats_uniform_on_patterned_data_and_alpha_from_grid():
    seqs = [[0, 1, 2, 3] * 10 for _ in range(5)]
    alpha, scores = tune_alpha(1, range(4), seqs, seqs, grid=(0.01, 1.0))
    assert alpha == 0.01 and set(scores) == {0.01, 1.0}
    m = MarkovChain(1, range(4), alpha).fit(seqs)
    assert perplexity(m.prob, seqs, 1) < 1.1 < perplexity(lambda c, t: 0.25, seqs, 1)


def test_sampling_is_seeded():
    m = MarkovChain(1, "abc", 0.5).fit(["abcabcab"])
    a = [m.sample(random.Random(3), "a") for _ in range(5)]
    b = [m.sample(random.Random(3), "a") for _ in range(5)]
    assert a == b


# --- POP909: rótulos e tokens ----------------------------------------------------------------


def test_note_and_chord_parsing():
    assert [note_pc(n) for n in ("C", "Bb", "C#", "Fb", "B#")] == [0, 10, 1, 4, 0]
    c = parse_chord("Bb:min7/b7")
    assert (c.root, c.quality) == (10, "min7")
    assert parse_chord("G:sus4(b7)").quality == "7"
    assert parse_chord("A:hdim7").quality == "m7b5"
    assert parse_chord("N") is None
    for bad in ("H:maj", "C:weird", "Cx:maj"):
        with pytest.raises(ValueError):
            parse_chord(bad)


def _song(chords, keys=((0.0, 100.0, 0, "maj"),), melody=()):
    segs = [ChordSeg(float(i), float(i + 1), parse_chord(lab)) for i, lab in enumerate(chords)]
    return Song("x", 480, 0.5, [KeySeg(*k) for k in keys], segs, list(melody))


def test_degree_tokens_merge_repeats_and_break_on_n_and_chromatic():
    s = _song(["C:maj", "C:maj7", "F:maj", "G:7", "N", "A:min", "D:min", "Eb:maj", "F:maj", "G:maj"])
    assert harmony_sequences(s)["maj"] == [[0, 3, 4], [5, 1], [3, 4]]
    assert harmony_sequences(s)["min"] == []
    rich = harmony_sequences(s, "rich")["maj"]
    assert rich[0][:2] == ["0:maj", "0:maj7"]  # rich distingue qualidade


def test_key_change_breaks_sequence_and_uses_local_tonic():
    s = _song(["C:maj", "G:maj", "A:min", "E:7", "A:min"],
              keys=((0.0, 2.0, 0, "maj"), (2.0, 9.0, 9, "min")))
    seqs = harmony_sequences(s)
    assert seqs["maj"] == [[0, 4]] and seqs["min"] == [[0, 4, 0]]


def test_melody_phrases_and_durations():
    notes = [MelNote(0, 1, 60, 0), MelNote(1, 0.5, 62, 0), MelNote(1.5, 0.5, 79, 0),
             MelNote(10, 1, 60, 0), MelNote(11, 1, 62, 0)]  # pausa de 8 tempos → nova frase (2 notas, descartada)
    assert melody_sequences(_song([], melody=notes)) == [([2, 12], [1.0, 0.5, 0.5])]
    assert quantize_duration(0.3) == 0.25 and quantize_duration(1.3) == 1.5
    with pytest.raises(ValueError):
        quantize_duration(0)


def test_split_is_deterministic_disjoint_and_complete():
    ids = [f"{i:03d}" for i in range(1, 101)]
    a, b = split_ids(ids, seed=0), split_ids(ids, seed=0)
    assert a == b and {k: len(v) for k, v in a.items()} == {"test": 10, "valid": 10, "train": 80}
    assert sorted(a["train"] + a["valid"] + a["test"]) == ids
    assert split_ids(ids, seed=1)["test"] != a["test"]


@pytest.mark.skipif(not DEFAULT_ROOT.is_dir(), reason="POP909 não baixado")
def test_real_song_001():
    s = load_song(DEFAULT_ROOT / "001")
    assert s.keys[0].tonic == 6 and s.keys[0].mode == "maj"  # Gb:maj
    assert s.chords[4].chord.root == 11 and len(s.melody) > 100
    assert all(b.start >= a.start for a, b in zip(s.melody, s.melody[1:], strict=False))


# --- modelo aprendido no compositor ----------------------------------------------------------


def test_scale_mode():
    assert learned.scale_mode(Scale(0, "major")) == "maj"
    assert learned.scale_mode(Scale(9, "minor")) == "min"
    assert learned.scale_mode(Scale(2, "dorian")) == "min"
    assert learned.scale_mode(Scale(7, "mixolydian")) == "maj"


def test_saved_pop909_table_is_a_valid_markov_matrix():
    assert learned.degree_transitions("heuristic", Scale(0, "major")) is None
    for sc in (Scale(0, "major"), Scale(9, "minor")):
        t = learned.degree_transitions("pop909", sc)
        assert set(t) == set(range(7))
        for a, row in t.items():
            assert a not in row and math.isclose(sum(row.values()), 1.0, abs_tol=1e-4)
    with pytest.raises(ValueError):
        learned.degree_transitions("nope", Scale(0, "major"))


def test_progression_follows_given_table():
    table = {d: {(d + 3) % 7: 1.0} for d in range(7)}
    chords = functional_progression(Scale(0, "major"), 5, random.Random(0), sevenths=False,
                                    cadence=False, transitions=table)
    assert [c.root for c in chords] == [0, 5, 11, 4, 9]  # I IV vii iii vi


def test_composer_learned_model_is_optional_and_reproducible():
    base = CompositionParams(key="A", scale="minor", seed=5, drums=False)
    h = compose(base)
    p1 = compose(CompositionParams(key="A", scale="minor", seed=5, drums=False,
                                   harmony_model="pop909"))
    p2 = compose(CompositionParams(key="A", scale="minor", seed=5, drums=False,
                                   harmony_model="pop909"))
    assert h.id != p1.id and p1.id == p2.id
    assert [c.symbol for c in p1.chords] == [c.symbol for c in p2.chords]
    assert p1.provenance.parameters["harmony_model"] == "pop909"
    with pytest.raises(ValueError):
        compose(CompositionParams(harmony_model="nope"))
