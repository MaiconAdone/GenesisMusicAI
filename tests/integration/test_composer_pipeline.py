import json

import pytest
from pydantic import ValidationError
from scipy.io import wavfile

from core.gmr.schema import GMR
from engines.composer.composer import CompositionParams, SectionSpec, compose
from engines.critic.metrics import evaluate
from engines.synthesis.render import read_midi_notes, to_json, to_midi, to_wav


def _strip(g: GMR) -> dict:
    d = g.model_dump(mode="json")
    d["provenance"].pop("created_at")
    return d


@pytest.mark.parametrize("key,scale,seed", [("D", "minor", 42), ("C", "major", 1), ("F#", "dorian", 7),
                                            ("Bb", "major", 123), ("A", "harmonic_minor", 9)])
def test_compose_valid_and_reproducible(key, scale, seed):
    p = CompositionParams(key=key, scale=scale, seed=seed)
    g1, g2 = compose(p), compose(p)
    assert _strip(g1) == _strip(g2)  # reprodutibilidade por seed
    GMR.model_validate(g1.model_dump())  # schema valido
    m = evaluate(g1)
    assert m["constraint_satisfaction"] == 1.0
    assert m["melody"]["chord_tone_ratio_strong_beats"] == 1.0
    assert m["melody"]["leaps_over_octave"] == 0
    assert {t.role for t in g1.tracks} == {"melody", "harmony", "bass", "drums"}


def test_constraints_over_many_seeds():
    """Meta do MASTER_PROMPT: restricoes explicitas >= 95% (aqui exigimos 100% em 40 seeds)."""
    scales = ["major", "minor", "dorian", "harmonic_minor", "mixolydian"]
    for seed in range(40):
        g = compose(CompositionParams(key="CDEFGAB"[seed % 7], scale=scales[seed % 5], seed=seed))
        m = evaluate(g)
        assert m["constraint_satisfaction"] == 1.0, seed
        assert m["melody"]["leaps_over_octave"] == 0, seed
        assert m["melody"]["chord_tone_ratio_strong_beats"] == 1.0, seed
        # SubV7 sempre resolve meio-tom abaixo; V7 secundario resolve por quinta ou no SubV do alvo
        for a, b in zip(g.chords, g.chords[1:]):
            if "tritone_sub" in a.tags:
                assert (a.root - b.root) % 12 == 1, (seed, a.symbol, b.symbol)
            if "secondary_dominant" in a.tags:
                assert (a.root - b.root) % 12 in (7, 1), (seed, a.symbol, b.symbol)


def test_different_seeds_differ():
    a = compose(CompositionParams(seed=1))
    b = compose(CompositionParams(seed=2))
    assert [c.symbol for c in a.chords] != [c.symbol for c in b.chords] or \
        [n.pitch for n in a.tracks[0].notes] != [n.pitch for n in b.tracks[0].notes]


def test_exports_roundtrip(tmp_path):
    p = CompositionParams(seed=5, form=[SectionSpec("A", 4, 0.5), SectionSpec("B", 4, 0.8)])
    g = compose(p)
    mid = to_midi(g, tmp_path / "x.mid")
    notes = read_midi_notes(mid)
    assert len(notes) == sum(len(t.notes) for t in g.tracks)
    js = to_json(g, tmp_path / "x.json")
    assert GMR.model_validate(json.loads(js.read_text(encoding="utf-8"))).id == g.id
    info = to_wav(g, tmp_path / "x.wav", sr=22050)
    sr, data = wavfile.read(tmp_path / "x.wav")
    assert sr == 22050 and data.ndim == 2 and data.shape[1] == 2
    assert abs(data).max() <= 32767 and abs(data).max() >= 29000  # normalizado a -1 dBFS (~29204)
    assert info["duration_s"] >= 8 * 4 * 60 / g.bpm


def test_gmr_rejects_invalid_note():
    g = compose(CompositionParams(seed=3, form=[SectionSpec("A", 2, 0.5)]))
    d = g.model_dump()
    d["tracks"][0]["notes"][0]["velocity"] = 0
    with pytest.raises(ValidationError):
        GMR.model_validate(d)
