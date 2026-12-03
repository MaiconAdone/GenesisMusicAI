"""Genesis Rhythm v1: Transformer causal pequeno sobre tokens de ritmo (IOI em semicolcheias).

Entrada: [BOS, t1, …, t(n-1)] → prevê t1…tn. Avaliação em bits/token, comparável aos modelos de
Markov (mesmos tokens, mesmas posições). Requer PyTorch (dependência opcional `neural`).
"""

from __future__ import annotations

import math
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import torch
from torch import nn
from torch.nn import functional as F

MODEL_VERSION = "1"
BOS = 0
IGNORE = -100


@dataclass(frozen=True)
class RhythmConfig:
    vocab: int = 16          # tokens 1..vocab (0 = BOS)
    d_model: int = 256
    n_layers: int = 6
    n_heads: int = 4
    d_ff: int = 1024
    dropout: float = 0.1
    max_len: int = 256


class RhythmTransformer(nn.Module):
    def __init__(self, cfg: RhythmConfig):
        super().__init__()
        self.cfg = cfg
        self.tok = nn.Embedding(cfg.vocab + 1, cfg.d_model)
        self.pos = nn.Embedding(cfg.max_len, cfg.d_model)
        layer = nn.TransformerEncoderLayer(cfg.d_model, cfg.n_heads, cfg.d_ff, cfg.dropout,
                                           activation="gelu", batch_first=True, norm_first=True)
        self.blocks = nn.TransformerEncoder(layer, cfg.n_layers, enable_nested_tensor=False)
        self.norm = nn.LayerNorm(cfg.d_model)
        self.head = nn.Linear(cfg.d_model, cfg.vocab)  # classe k ↔ token k+1
        self.drop = nn.Dropout(cfg.dropout)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        n = x.shape[1]
        if n > self.cfg.max_len:
            raise ValueError(f"sequência {n} > max_len {self.cfg.max_len}")
        pos = torch.arange(n, device=x.device)
        h = self.drop(self.tok(x) + self.pos(pos))
        mask = nn.Transformer.generate_square_subsequent_mask(n, device=x.device)
        h = self.blocks(h, mask=mask, is_causal=True)
        return self.head(self.norm(h))


def n_params(model: nn.Module) -> int:
    return sum(p.numel() for p in model.parameters())


def training_windows(seqs: Sequence[Sequence[int]], max_len: int) -> list[tuple[list[int], list[int]]]:
    """(entrada, alvo) por janela; frases longas viram janelas consecutivas sem sobreposição."""
    out = []
    for s in seqs:
        inp = [BOS, *s[:-1]]
        for k in range(0, len(s), max_len):
            out.append((inp[k:k + max_len], list(s[k:k + max_len])))
    return out


def _batch(windows, device) -> tuple[torch.Tensor, torch.Tensor]:
    n = max(len(i) for i, _ in windows)
    x = torch.full((len(windows), n), BOS, dtype=torch.long)
    y = torch.full((len(windows), n), IGNORE, dtype=torch.long)
    for r, (i, t) in enumerate(windows):
        x[r, :len(i)] = torch.tensor(i)
        y[r, :len(t)] = torch.tensor(t) - 1
    return x.to(device), y.to(device)


@torch.no_grad()
def sequence_log2probs(model: RhythmTransformer, seq: Sequence[int], device: str) -> list[float]:
    """log2 P(t_i | contexto) para cada posição; contexto limitado a max_len (janela deslizante
    com passo max_len/2: cada posição usa ≥ max_len/2 tokens anteriores quando existem)."""
    model.eval()
    L = model.cfg.max_len
    half = L // 2
    inp = [BOS, *seq[:-1]]
    out: list[float] = []
    st = 0
    while len(out) < len(seq):
        # janela st cobre [st, st+L); é dona de [st, st+L) se st == 0, senão de [st+half, st+L)
        x = torch.tensor([inp[st:st + L]], device=device)
        logp = F.log_softmax(model(x).float(), dim=-1)[0] / math.log(2)
        tgt = torch.tensor(seq[st:st + L], device=device) - 1
        lp = logp.gather(1, tgt[:, None])[:, 0].tolist()
        out.extend(lp[0 if st == 0 else half:])
        st += half if st or len(seq) > L else L
    return out


def evaluate_bits(model: RhythmTransformer, seqs: Sequence[Sequence[int]], device: str,
                  from_pos: int = 0) -> tuple[float, int]:
    total, n = 0.0, 0
    for s in seqs:
        lp = sequence_log2probs(model, s, device)
        for i in range(from_pos, len(s)):
            total -= lp[i]
            n += 1
    return total / n, n


@dataclass
class TrainResult:
    best_epoch: int
    best_valid_bits: float
    epochs_run: int
    seconds: float
    peak_vram_mib: float | None
    history: list[dict]


def train(model: RhythmTransformer, train_seqs, valid_seqs, device: str, seed: int = 0,
          epochs: int = 40, batch_size: int = 64, lr: float = 3e-4, weight_decay: float = 0.1,
          patience: int = 5, valid_from: int = 0, log=print) -> TrainResult:
    """AdamW + cosseno com aquecimento; bf16 na GPU; early stopping pela validação (bits/token).
    Restaura os pesos da melhor época."""
    torch.manual_seed(seed)
    gen = torch.Generator().manual_seed(seed)
    model.to(device)
    windows = training_windows(train_seqs, model.cfg.max_len)
    steps_per_epoch = math.ceil(len(windows) / batch_size)
    total, warm = steps_per_epoch * epochs, steps_per_epoch
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=weight_decay, betas=(0.9, 0.95))
    sched = torch.optim.lr_scheduler.LambdaLR(
        opt, lambda s: min(1.0, (s + 1) / warm) * 0.5 * (1 + math.cos(math.pi * min(1.0, s / total))))
    cuda = device.startswith("cuda")
    if cuda:
        torch.cuda.reset_peak_memory_stats()
    best, best_state, best_epoch, bad, hist = math.inf, None, -1, 0, []
    t0 = time.perf_counter()
    for ep in range(epochs):
        model.train()
        order = torch.randperm(len(windows), generator=gen).tolist()
        tl, tn = 0.0, 0
        for b in range(0, len(order), batch_size):
            x, y = _batch([windows[i] for i in order[b:b + batch_size]], device)
            with torch.autocast("cuda", dtype=torch.bfloat16, enabled=cuda):
                logits = model(x)
            loss = F.cross_entropy(logits.float().reshape(-1, model.cfg.vocab), y.reshape(-1),
                                   ignore_index=IGNORE)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
            k = int((y != IGNORE).sum())
            tl, tn = tl + loss.item() * k, tn + k
        vb, _ = evaluate_bits(model, valid_seqs, device, valid_from)
        hist.append({"epoch": ep, "train_bits": round(tl / tn / math.log(2), 4),
                     "valid_bits": round(vb, 4), "lr": opt.param_groups[0]["lr"]})
        log(f"época {ep:2d}  treino {hist[-1]['train_bits']:.4f}  validação {vb:.4f} bits")
        if vb < best - 1e-4:
            best, best_epoch, bad = vb, ep, 0
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
        else:
            bad += 1
            if bad >= patience:
                break
    model.load_state_dict(best_state)
    peak = round(torch.cuda.max_memory_allocated() / 2**20, 1) if cuda else None
    return TrainResult(best_epoch, round(best, 4), len(hist), round(time.perf_counter() - t0, 1),
                       peak, hist)


@torch.no_grad()
def sample(model: RhythmTransformer, n: int, seed: int, device: str = "cpu",
           prefix: Sequence[int] = (), temperature: float = 1.0) -> list[int]:
    """Amostra n tokens (determinístico na CPU para a mesma seed)."""
    model.eval().to(device)
    gen = torch.Generator(device=device).manual_seed(seed)
    seq = list(prefix)
    for _ in range(n):
        ctx = [BOS, *seq][-model.cfg.max_len:]
        logits = model(torch.tensor([ctx], device=device))[0, -1].float() / temperature
        k = torch.multinomial(F.softmax(logits, -1), 1, generator=gen).item()
        seq.append(k + 1)
    return seq[len(prefix):]


def save(model: RhythmTransformer, path: Path, meta: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"version": MODEL_VERSION, "config": asdict(model.cfg), "meta": meta,
                "state_dict": model.state_dict()}, path)


def load(path: Path, device: str = "cpu") -> tuple[RhythmTransformer, dict]:
    ck = torch.load(path, map_location=device, weights_only=True)
    model = RhythmTransformer(RhythmConfig(**ck["config"]))
    model.load_state_dict(ck["state_dict"])
    return model.to(device).eval(), ck["meta"]
