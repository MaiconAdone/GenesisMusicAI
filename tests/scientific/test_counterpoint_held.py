"""Nota sustentada da contramelodia contra os ataques da melodia (item 19 do roadmap, v0.19.0)."""

from core.gmr.schema import Note
from core.gmr.timeline import attacks_between
from engines.composer.composer import CompositionParams, compose
from engines.counterpoint import florid as F
from engines.counterpoint import fourth as Q
from engines.counterpoint import species as S
from engines.critic.metrics import evaluate
from scientific_core.music_theory.scales import Scale

C = Scale(0, "major")
CMAJ = (0, 4, 7)


def _n(p, start, dur):
    return Note(pitch=p, start=start, duration=round(dur * 0.95, 6), velocity=80)


def test_held_clash_cases():
    # cp Mi4 (64) sustentado; ataques da melodia acima
    assert not S.held_clash(64, [(72, False, CMAJ, 1.0)], above=False)  # Do5: 6a menor
    assert S.held_clash(64, [(74, False, CMAJ, 1.0)], above=False)  # Re5 fora do acorde, salto: 7a
    assert not S.held_clash(64, [(74, True, CMAJ, 1.0)], above=False)  # Re5 de passagem na melodia
    assert not S.held_clash(67, [(72, False, CMAJ, 1.0)], above=False)  # 4a Sol-Do, ambos no acorde
    assert S.held_clash(67, [(72, False, (2, 5, 9), 1.0)], above=False)  # 4a fora do acorde
    assert S.held_clash(64, [(62, True, CMAJ, 1.0)], above=False)  # cruzamento, mesmo tratado
    assert not S.held_clash(64, [(66, False, (), 1.0)], above=False, allow={2})  # retardo
    assert not S.held_clash(64, [(74, False, CMAJ, 0.0)], above=False, skip_start=True)


def test_attacks_between_marks_stepwise_notes():
    mel = [_n(72, 0, 1), _n(74, 1, 0.5), _n(76, 1.5, 0.5), _n(81, 2, 1), _n(79, 3, 1)]
    ev = attacks_between(mel, 0.0, 3.0, lambda t: CMAJ)
    assert [(p, tr, off) for p, tr, _, off in ev] == [(74, True, 1.0), (76, False, 1.5), (81, False, 2.0)]
    assert attacks_between(mel, 1.0, 2.0, lambda t: (), include_start=True)[0][0] == 74
    assert attacks_between(mel, 1.0, 2.0, lambda t: ())[0][0] == 76


def test_engines_report_held_dissonance():
    cf = [60, 62, 60]
    inner = [[(65, False, (), 1.0)], [], []]  # Fa atacado sob o Sol do contraponto (2a)
    assert "held_dissonance" in {v.rule for v in S.check_pair(cf, [55, 53, 48], C, False, "free", inner)}
    assert "held_dissonance" not in {v.rule for v in S.check_pair(cf, [55, 53, 48], C, False, "free")}
    cp2 = [55, 57, 59, 57, 55]
    inner2 = [[(65, False, (), 0.5)], [], [], [], []]
    assert "held_dissonance" in {v.rule for v in F.check(cf, cp2, C, 2, False, "free", inner=inner2)}
    # 4a especie: retardo 2-3 ligado (Do sob Re) com a melodia atacando Re de novo: aceito
    cp4 = [48, 60, 60, 59, 60]
    inner4 = [[], [], [(62, False, (), 0.5)], [], []]
    assert Q.check(cf, cp4, C, False, "free", inner=inner4) == []


def test_composer_reduces_held_clashes_and_reports_fallbacks():
    for species in (1, 3):
        clashes = points = 0
        for seed in range(4):
            g = compose(CompositionParams(key="D", scale="minor", seed=seed, counterpoint=True,
                                          counterpoint_species=species))
            rep = g.constraints["counterpoint"]
            assert {"held_relaxed", "held_soft", "held_unchecked", "shortened_finals"} <= rep.keys()
            assert rep["held_unchecked"] == 0 and rep["solved"] == rep["segments"]
            cp = evaluate(g)["counterpoint"]
            clashes += cp["held_clashes"]
            points += cp["held_points"]
        assert points > 100 and clashes / points < 0.15, (species, clashes, points)
