import pytest

from core.reasoning.nl_parser import normalize, parse
from engines.composer.composer import compose
from engines.critic.metrics import evaluate

EXAMPLE = ("Crie uma composição instrumental original de quatro minutos, em Ré menor, com piano, "
           "violoncelo e cordas, utilizando polirritmia 3:2, dominantes secundárias, desenvolvimento "
           "motívico e modulação para Fá maior. Desenvolva uma introdução suave, um clímax e uma "
           "resolução final.")


def test_normalize():
    assert normalize("  Ré  MENOR ") == "re menor"


def test_master_prompt_example():
    r = parse(EXAMPLE)
    p = r.params
    assert (p.key, p.scale) == ("D", "minor")
    assert p.polyrhythm == (3, 2)
    assert p.secondary_dominant_prob == 0.6
    assert {k: v.name for k, v in p.instruments.items()} == \
        {"melody": "Piano", "bass": "Cello", "harmony": "Strings"}
    assert p.drums is False  # conjunto camerístico sem percussão pedida
    assert r.target_duration_s == 240
    assert abs(r.actual_duration_s - 240) / 240 < 0.05
    assert [s.name for s in p.form] == ["intro", "A", "B", "A2", "outro"]
    tens = {s.name: s.tension for s in p.form}
    assert tens["B"] == max(tens.values()) and tens["intro"] < 0.2 and tens["outro"] < 0.2
    assert p.modulation == ("F", "major") and r.recognized["modulation"] == "F major"
    assert r.unsupported == []


@pytest.mark.parametrize("text,key,scale", [
    ("algo em fá sustenido menor", "F#", "minor"),
    ("uma peça em si bemol maior", "Bb", "major"),
    ("song in E flat major", "Eb", "major"),
    ("tema em Ré dórico", "D", "dorian"),
    ("em lá menor harmônica", "A", "harmonic_minor"),
    ("in g mixolydian", "G", "mixolydian"),
])
def test_keys(text, key, scale):
    p = parse(text).params
    assert (p.key, p.scale) == (key, scale)


@pytest.mark.parametrize("text,bpm", [("a 120 bpm", 120), ("bem lento", 70), ("algo rápido", 132),
                                      ("nada dito", 96)])
def test_tempo(text, bpm):
    assert parse(text).params.bpm == bpm


@pytest.mark.parametrize("text,seconds", [("dois minutos", 120), ("2 min e 30 segundos", 150),
                                          ("90 segundos", 90), ("1,5 minutos", 90)])
def test_duration(text, seconds):
    r = parse(text + " a 96 bpm")
    assert r.target_duration_s == seconds
    assert abs(r.actual_duration_s - max(seconds, 40)) / seconds < 0.12


def test_explicit_bars_seed_title_and_flags():
    r = parse('Peça "x" em C major, 24 compassos, seed 7, titulo "Aurora", substituição de trítono, '
              "sem bateria")
    p = r.params
    assert sum(s.bars for s in p.form) == 24 and p.seed == 7 and p.title == "Aurora"
    assert p.tritone_sub_prob == 0.9 and p.drums is False


def test_instrument_roles_and_drums():
    p = parse("flauta, baixo elétrico, harpa e bateria").params
    assert {k: v.name for k, v in p.instruments.items()} == \
        {"melody": "Flute", "bass": "Electric Bass", "harmony": "Harp"}
    assert p.drums is True


def test_unsupported_reported():
    r = parse("pentatônica com letra e partitura")
    joined = " ".join(r.unsupported)
    assert "pentatonica" in joined and "voz/letra" in joined and "partitura" in joined


def test_reharmonization_flag():
    assert parse("com reharmonização").params.plr_reharm_prob == 0.6
    assert parse("sem reharmonização").params.plr_reharm_prob == 0.0
    assert parse("modulação para algum lugar").unsupported


def test_example_composes_with_constraints():
    r = parse(EXAMPLE)
    g = compose(r.params)
    m = evaluate(g)
    assert m["constraint_satisfaction"] == 1.0
    assert m["constraints"]["modulation_ok"] is True
    assert m["tonal_regions"] == ["D minor", "F major", "D minor"]
    assert {t.name for t in g.tracks} == {"Piano", "Cello", "Strings"}
    assert m["harmony"]["secondary_dominants"] > 0
    # 3:2 real: no B (tensao >= 0.6) a harmonia ataca em tercinas e o baixo em seminimas
    b = next(s for s in g.sections if s.name == "B")
    t0 = b.start_bar * 4.0
    harm = {round(n.start - t0, 4) for n in g.tracks[1].notes if t0 <= n.start < t0 + 2}
    bass = {round(n.start - t0, 4) for n in g.tracks[2].notes if t0 <= n.start < t0 + 2}
    assert harm == {0.0, 0.6667, 1.3333} and bass == {0.0, 1.0}
