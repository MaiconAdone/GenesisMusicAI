import xml.etree.ElementTree as ET

import numpy as np
import pytest
import soundfile as sf

from core.gmr.schema import ChordEvent
from engines.composer.composer import CompositionParams, SectionSpec, compose
from engines.notation import musicxml as MX
from engines.synthesis.render import export_audio, render_mix
from scientific_core.music_theory.chords import Chord


def _ce(root: int, q: str) -> ChordEvent:
    c = Chord(root, q)
    return ChordEvent(start=0, duration=4, root=root, quality=q, symbol=c.symbol,
                      pitch_classes=list(c.pitch_classes))


def _names(sp, ch):
    acc = {-2: "bb", -1: "b", 0: "", 1: "#"}
    return [s + acc[a] for s, a, _ in (sp.spell(60 + pc, ch) for pc in ch.pitch_classes)]


def test_key_fifths():
    assert MX.key_fifths(2, "minor") == -1 and MX.key_fifths(5, "major") == -1
    assert MX.key_fifths(7, "major") == 1 and MX.key_fifths(2, "dorian") == 0
    assert MX.key_fifths(3, "major") == -3 and MX.key_fifths(6, "major") == 6


@pytest.mark.parametrize("tonic,scale,root,q,expected", [
    (2, "minor", 2, "7", ["D", "F#", "A", "C"]),          # V7/iv
    (2, "minor", 3, "7", ["Eb", "G", "Bb", "Db"]),        # SubV7
    (2, "minor", 9, "7", ["A", "C#", "E", "G"]),          # V7 (sensivel elevada)
    (2, "minor", 1, "dim7", ["C#", "E", "G", "Bb"]),      # viio7
    (0, "major", 10, "maj7", ["Bb", "D", "F", "A"]),      # bVII
    (0, "major", 2, "7", ["D", "F#", "A", "C"]),          # V7/V
    (5, "major", 4, "7", ["E", "G#", "B", "D"]),          # V7/vi em Fa
])
def test_chord_aware_spelling(tonic, scale, root, q, expected):
    assert _names(MX.speller_for(tonic, scale), _ce(root, q)) == expected


def test_spelling_without_chord_and_octaves():
    sp = MX.speller_for(0, "major")
    assert sp.spell(70)[:2] == ("B", -1) and sp.spell(66)[:2] == ("F", 1)
    assert MX.speller_for(2, "minor").spell(61)[:2] == ("C", 1)  # sensivel de Re menor
    assert MX.speller_for(6, "major").spell(65) == ("E", 1, 4)  # E#4 = MIDI 65


def test_decompose():
    for d in range(1, 200):
        figs = MX.decompose(d)
        assert sum(f[0] for f in figs) == d


def _roundtrip(g, tmp_path):
    p = tmp_path / "s.musicxml"
    MX.to_musicxml(g, p)
    assert p.read_bytes().startswith(b"<?xml")
    ET.parse(p)  # bem formado
    score = MX.read_musicxml(p)
    total = sum(s.bars for s in g.sections) * 48
    assert len(score["parts"]) == len(g.tracks)
    for i, t in enumerate(g.tracks, start=1):
        assert set(score["measure_durations"][f"P{i}"]) == {48}
        exp = sorted((-1 if t.is_drum else p_, e.start, e.end - e.start)
                     for e in MX.track_events(t, total) for p_ in e.pitches)
        assert sorted(score["notes"][f"P{i}"]) == exp
    return p, score


@pytest.mark.parametrize("seed", range(6))
def test_musicxml_roundtrip_full_featured(seed, tmp_path):
    g = compose(CompositionParams(seed=seed, counterpoint=True, modulation=("F", "major")))
    _roundtrip(g, tmp_path)


def test_musicxml_key_change_and_triplets(tmp_path):
    g = compose(CompositionParams(key="C", scale="major", modulation=("G", "major"), seed=2))
    p, _ = _roundtrip(g, tmp_path)
    root = ET.parse(p).getroot()
    part = root.find("part")
    fifths = {int(m.get("number")): int(m.find("attributes/key/fifths").text)
              for m in part.findall("measure") if m.find("attributes/key") is not None}
    b = g.key_regions[1]
    assert fifths[1] == 0 and fifths[b.start_bar + 1] == 1
    assert root.findall(".//time-modification")  # tercinas da polirritmia 3:2


def test_spelled_progression_uses_flats():
    g = compose(CompositionParams(seed=42))
    prog = MX.spelled_progression(g)
    assert len(prog) == len(g.chords)
    assert "Eb7" in prog and not any("D#" in c or "A#" in c for c in prog)


def test_audio_formats_and_stems(tmp_path):
    g = compose(CompositionParams(seed=1, form=[SectionSpec("A", 2, 0.5), SectionSpec("B", 2, 0.8)]))
    info = export_audio(g, tmp_path / "x", ["wav", "flac", "mp3", "ogg"], sr=22050,
                        stems_dir=tmp_path / "stems")
    for fmt in ("wav", "flac", "mp3", "ogg"):
        f = info["files"][fmt]
        assert f["sample_rate"] == 22050 and f["channels"] == 2 and f["bytes"] > 0
        assert abs(f["duration_s"] - info["mix"]["duration_s"]) < 0.2
    wav, _ = sf.read(tmp_path / "x.wav")
    flac, _ = sf.read(tmp_path / "x.flac")
    assert np.array_equal(wav, flac)  # FLAC sem perdas
    assert info["files"]["mp3"]["bytes"] < info["files"]["flac"]["bytes"] < info["files"]["wav"]["bytes"]
    assert abs(info["mix"]["peak_dbfs"] + 1.0) < 0.01
    mix, stems = render_mix(g, 22050)
    assert np.allclose(np.sum(stems, axis=0), mix)
    assert set(info["stems"]) == {t.name for t in g.tracks}
