"""Acustica: serie harmonica, sintese aditiva, batimentos, Lissajous e analise espectral (FFT)."""

from __future__ import annotations

import numpy as np

DEFAULT_SR = 44100


def harmonic_series(f0: float, n: int) -> np.ndarray:
    """f_k = k * f0, k = 1..n."""
    return f0 * np.arange(1, n + 1, dtype=float)


def time_axis(duration: float, sr: int = DEFAULT_SR) -> np.ndarray:
    return np.arange(round(duration * sr)) / sr


def additive(freqs, amps, phases=None, duration: float = 1.0, sr: int = DEFAULT_SR) -> np.ndarray:
    """s(t) = sum_k A_k sin(2 pi f_k t + phi_k). Parciais acima de Nyquist sao descartadas."""
    t = time_axis(duration, sr)
    freqs = np.asarray(freqs, float)
    amps = np.asarray(amps, float)
    phases = np.zeros_like(freqs) if phases is None else np.asarray(phases, float)
    mask = freqs < sr / 2
    if not mask.any():
        return np.zeros_like(t)
    return (amps[mask, None] * np.sin(2 * np.pi * freqs[mask, None] * t + phases[mask, None])).sum(0)


def beat_frequency(f1: float, f2: float) -> float:
    return abs(f1 - f2)


def lissajous(a: float, b: float, delta: float, A: float = 1.0, B: float = 1.0, n: int = 1000):
    """x(t)=A sin(a t + delta); y(t)=B sin(b t), t em [0, 2pi]."""
    t = np.linspace(0, 2 * np.pi, n)
    return A * np.sin(a * t + delta), B * np.sin(b * t)


def spectrum(x: np.ndarray, sr: int = DEFAULT_SR) -> tuple[np.ndarray, np.ndarray]:
    """Espectro de magnitude com janela de Hann (rfft)."""
    w = np.hanning(len(x))
    mag = np.abs(np.fft.rfft(x * w)) / (w.sum() / 2)
    freqs = np.fft.rfftfreq(len(x), 1 / sr)
    return freqs, mag


def dominant_frequency(x: np.ndarray, sr: int = DEFAULT_SR) -> float:
    """Pico espectral com interpolacao parabolica."""
    freqs, mag = spectrum(x, sr)
    k = int(np.argmax(mag[1:]) + 1)
    if 1 <= k < len(mag) - 1:
        a, b, c = np.log(mag[k - 1] + 1e-12), np.log(mag[k] + 1e-12), np.log(mag[k + 1] + 1e-12)
        p = 0.5 * (a - c) / (a - 2 * b + c)
        return float((k + p) * sr / len(x))
    return float(freqs[k])


def stft(x: np.ndarray, n_fft: int = 2048, hop: int = 512) -> np.ndarray:
    """STFT de magnitude (frames x bins)."""
    w = np.hanning(n_fft)
    frames = [np.abs(np.fft.rfft(x[i:i + n_fft] * w)) for i in range(0, len(x) - n_fft + 1, hop)]
    return np.array(frames)


def adsr(n: int, sr: int, a: float = 0.01, d: float = 0.1, s: float = 0.7, r: float = 0.1) -> np.ndarray:
    """Envelope ADSR com n amostras (release contida no final)."""
    env = np.full(n, s, float)
    na, nd, nr = int(a * sr), int(d * sr), int(r * sr)
    na = min(na, n)
    env[:na] = np.linspace(0, 1, na, endpoint=False) if na else env[:na]
    nd = min(nd, n - na)
    env[na:na + nd] = np.linspace(1, s, nd, endpoint=False) if nd else env[na:na + nd]
    nr = min(nr, n)
    if nr:
        env[n - nr:] *= np.linspace(1, 0, nr)
    return env
