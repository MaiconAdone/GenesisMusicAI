import math

import pytest

torch = pytest.importorskip("torch")

from engines.neural import rhythm_model as rm
from engines.probabilistic.corpus_tokens import ioi_token

TINY = rm.RhythmConfig(d_model=32, n_layers=1, n_heads=2, d_ff=64, dropout=0.0, max_len=8)


def test_ioi_token_quantization():
    assert [ioi_token(b) for b in (0.01, 0.25, 0.5, 0.74, 1.0, 4.0, 9.0)] == [1, 1, 2, 3, 4, 16, 16]


def test_base_config_is_about_5m_params():
    assert 4_000_000 < rm.n_params(rm.RhythmTransformer(rm.RhythmConfig())) < 6_000_000


def test_windows_shift_targets_and_split_long_phrases():
    w = rm.training_windows([[3, 4, 5]], max_len=8)
    assert w == [([rm.BOS, 3, 4], [3, 4, 5], [0, 0, 0], [0, 0, 0])]
    long = list(range(1, 17)) + [1, 2]  # 18 tokens → janelas 8, 8, 2
    w = rm.training_windows([long], max_len=8)
    assert [len(t) for _, t, _, _ in w] == [8, 8, 2]
    assert w[1][:2] == (long[7:15], long[8:16])  # entrada é o alvo deslocado (sem BOS no meio)
    cond = rm.Item([4, 4], pos=[0, 4], chord_dist=[16, 12])
    assert rm.training_windows([cond], 8) == [([rm.BOS, 4], [4, 4], [0, 4], [16, 12])]


def test_causality_future_tokens_do_not_change_past_predictions():
    torch.manual_seed(0)
    m = rm.RhythmTransformer(TINY).eval()
    a = m(torch.tensor([[0, 3, 4, 5, 6]]))
    b = m(torch.tensor([[0, 3, 4, 9, 1]]))
    torch.testing.assert_close(a[0, :3], b[0, :3])


def test_sliding_log2probs_match_direct_and_cover_every_position():
    torch.manual_seed(0)
    m = rm.RhythmTransformer(TINY).eval()
    short = [2, 4, 4, 2, 1]
    lp = rm.sequence_log2probs(m, short, "cpu")
    direct = torch.log_softmax(m(torch.tensor([[0, *short[:-1]]])), -1)[0] / math.log(2)
    assert lp == pytest.approx([direct[i, t - 1].item() for i, t in enumerate(short)], abs=1e-5)
    long = [1 + (i % 7) for i in range(30)]  # > max_len: janelas deslizantes
    lp = rm.sequence_log2probs(m, long, "cpu")
    assert len(lp) == 30 and all(x < 0 for x in lp)
    # posição 10 usa a janela iniciada em 4 (contexto de 6 tokens)
    ref = torch.log_softmax(m(torch.tensor([[0, *long][4:12]])), -1)[0] / math.log(2)
    assert lp[10] == pytest.approx(ref[6, long[10] - 1].item(), abs=1e-5)


def test_training_learns_a_periodic_rhythm_and_roundtrips(tmp_path):
    seqs = [[4, 2, 2, 4, 2, 2, 4, 2, 2, 4, 2, 2] for _ in range(20)]
    m = rm.RhythmTransformer(TINY)
    before, _ = rm.evaluate_bits(m, seqs[:2], "cpu", from_pos=3)
    res = rm.train(m, seqs, seqs[:2], "cpu", epochs=30, batch_size=8, lr=3e-3, valid_from=3,
                   log=lambda *_: None)
    after, n = rm.evaluate_bits(m, seqs[:2], "cpu", from_pos=3)
    # uniforme = 4 bits; o padrão determinístico deve cair para bem menos de 1 bit/token
    assert n == 18 and after < 0.6 and after < 0.25 * before and res.best_valid_bits == pytest.approx(after, abs=1e-3)
    s1 = rm.sample(m, 9, seed=1, prefix=[4, 2, 2])
    assert s1 == rm.sample(m, 9, seed=1, prefix=[4, 2, 2]) and all(1 <= t <= 16 for t in s1)
    rm.save(m, tmp_path / "r.pt", {"x": 1})
    m2, meta = rm.load(tmp_path / "r.pt")
    assert meta == {"x": 1}
    assert rm.evaluate_bits(m2, seqs[:2], "cpu", 3)[0] == pytest.approx(after, abs=1e-6)


COND = rm.RhythmConfig(d_model=32, n_layers=1, n_heads=2, d_ff=64, dropout=0.0, max_len=16,
                       conditioned=True)


def test_conditioned_model_uses_metric_position():
    # mesmo histórico de IOIs, posições métricas diferentes ⇒ previsões diferentes após treino:
    # no tempo 1 vem semínima (4), no contratempo colcheia (2)
    items = [rm.Item([4, 2, 2, 4, 2, 2, 4, 2, 2, 4] * 1, [0, 4, 6, 8, 12, 14, 0, 4, 6, 8],
                     [16, 12, 10, 8, 4, 2, 16, 12, 10, 8]) for _ in range(16)]
    m = rm.RhythmTransformer(COND)
    rm.train(m, items, items[:2], "cpu", epochs=40, batch_size=8, lr=3e-3, log=lambda *_: None)
    bits, n = rm.evaluate_bits(m, items[:1], "cpu")
    assert n == 10 and bits < 0.6
    with pytest.raises(ValueError):
        m(torch.zeros(1, 3, dtype=torch.long))  # condicionado sem bar/chord


def test_sample_bars_fill_each_bar_exactly_and_are_seeded(tmp_path):
    torch.manual_seed(0)
    m = rm.RhythmTransformer(COND)
    bars = rm.sample_bars(m, 6, seed=3)
    assert len(bars) == 6 and all(sum(b) == 16 and all(1 <= t <= 16 for t in b) for b in bars)
    assert bars == rm.sample_bars(m, 6, seed=3)
    rm.save(m, tmp_path / "c.pt", {})
    m2, _ = rm.load(tmp_path / "c.pt")
    assert m2.cfg.conditioned and rm.sample_bars(m2, 6, seed=3) == bars
    with pytest.raises(ValueError):
        rm.sample(m, 3, seed=0)
    with pytest.raises(ValueError):
        rm.sample_bars(rm.RhythmTransformer(TINY), 1, seed=0)


def test_composer_neural_rhythm_is_optional_reproducible_and_valid(tmp_path):
    from engines.composer.composer import CompositionParams, compose
    from engines.critic.metrics import evaluate

    torch.manual_seed(0)
    ck = tmp_path / "r.pt"
    rm.save(rm.RhythmTransformer(COND), ck, {})
    kw = {"key": "C", "scale": "major", "seed": 9, "drums": False}
    cells = compose(CompositionParams(**kw))
    n1 = compose(CompositionParams(**kw, rhythm_model="neural", rhythm_checkpoint=str(ck)))
    n2 = compose(CompositionParams(**kw, rhythm_model="neural", rhythm_checkpoint=str(ck)))
    mel = next(t for t in n1.tracks if t.role == "melody").notes
    assert n1.id != cells.id and n1.id == n2.id
    assert mel == next(t for t in n2.tracks if t.role == "melody").notes
    assert all(evaluate(n1)["constraints"].values())
    with pytest.raises(FileNotFoundError):
        compose(CompositionParams(**kw, rhythm_model="neural", rhythm_checkpoint=str(tmp_path / "x")))
    with pytest.raises(ValueError):
        compose(CompositionParams(**kw, rhythm_model="nope"))


def test_motif_accepts_given_durations():
    import random

    from engines.melody.motif import generate_motif

    m = generate_motif(random.Random(0), 4.0, (1.0, 0.25, 0.75, 2.0))
    assert m.durations == (1.0, 0.25, 0.75, 2.0) and len(m.degrees) == 4
    with pytest.raises(ValueError):
        generate_motif(random.Random(0), 4.0, (1.0, 1.0))


def test_too_long_input_is_rejected():
    with pytest.raises(ValueError):
        rm.RhythmTransformer(TINY)(torch.zeros(1, 9, dtype=torch.long))
