"""Modelos matematicos de altura: frequencia, classes de altura, transformacoes e conjuntos.

Todas as funcoes sao deterministicas e independentes de redes neurais.
"""

from __future__ import annotations

import math
from collections.abc import Iterable

A4_MIDI = 69
A4_FREQ = 440.0
NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
_NAME_TO_PC = {n: i for i, n in enumerate(NOTE_NAMES)} | {
    "Db": 1, "Eb": 3, "Gb": 6, "Ab": 8, "Bb": 10, "Cb": 11, "Fb": 4, "E#": 5, "B#": 0,
}


def midi_to_freq(n: float, a4: float = A4_FREQ) -> float:
    """f(n) = a4 * 2**((n-69)/12)."""
    return a4 * 2.0 ** ((n - A4_MIDI) / 12.0)


def freq_to_midi(f: float, a4: float = A4_FREQ) -> float:
    """Inversa de midi_to_freq (resultado continuo, em semitons)."""
    if f <= 0:
        raise ValueError("frequencia deve ser positiva")
    return A4_MIDI + 12.0 * math.log2(f / a4)


def edo_freq(step: float, divisions: int = 12, f0: float = 261.6255653005986) -> float:
    """Afinacao em N divisoes iguais da oitava: f = f0 * 2**(step/N)."""
    if divisions <= 0:
        raise ValueError("divisions deve ser > 0")
    return f0 * 2.0 ** (step / divisions)


def cents(f1: float, f2: float) -> float:
    """Distancia em cents entre duas frequencias."""
    return 1200.0 * math.log2(f2 / f1)


def pc(n: int, modulus: int = 12) -> int:
    """Classe de altura: PC(n) = n mod 12."""
    return n % modulus


def transpose(n: int, k: int, modulus: int = 12) -> int:
    """T_k(n) = (n + k) mod 12."""
    return (n + k) % modulus


def invert(n: int, axis: int = 0, modulus: int = 12) -> int:
    """I(n, a) = (2a - n) mod 12."""
    return (2 * axis - n) % modulus


def fifth_up(n: int) -> int:
    """Q(n) = (n + 7) mod 12."""
    return (n + 7) % 12


def tritone_sub_root(root: int) -> int:
    """SubV7(r) = (r + 6) mod 12."""
    return (root + 6) % 12


def note_name(n: int) -> str:
    """Nome com oitava em notacao cientifica (C4 = 60)."""
    return f"{NOTE_NAMES[n % 12]}{n // 12 - 1}"


def name_to_pc(name: str) -> int:
    name = name.strip()
    try:
        return _NAME_TO_PC[name[:1].upper() + name[1:]]
    except KeyError as exc:
        raise ValueError(f"nome de nota desconhecido: {name}") from exc


# ---------------------------------------------------------------- conjuntos de classes de altura

def pc_set(notes: Iterable[int], modulus: int = 12) -> tuple[int, ...]:
    return tuple(sorted({n % modulus for n in notes}))


def transpose_set(s: Iterable[int], k: int, modulus: int = 12) -> tuple[int, ...]:
    return pc_set((x + k for x in s), modulus)


def invert_set(s: Iterable[int], axis: int = 0, modulus: int = 12) -> tuple[int, ...]:
    return pc_set((2 * axis - x for x in s), modulus)


def interval_vector(s: Iterable[int]) -> tuple[int, ...]:
    """Vetor intervalar <ic1..ic6> de um conjunto (mod 12)."""
    p = pc_set(s)
    v = [0] * 6
    for i, a in enumerate(p):
        for b in p[i + 1:]:
            d = (b - a) % 12
            ic = min(d, 12 - d)
            if ic:
                v[ic - 1] += 1
    return tuple(v)


def normal_form(s: Iterable[int]) -> tuple[int, ...]:
    """Forma normal (rotacao mais compacta, desempate pela esquerda - Rahn)."""
    p = list(pc_set(s))
    if len(p) <= 1:
        return tuple(p)
    rots = [p[i:] + [x + 12 for x in p[:i]] for i in range(len(p))]

    def key(r: list[int]) -> tuple[int, ...]:
        return tuple(r[-k] - r[0] for k in range(1, len(r)))

    best = min(rots, key=key)
    return tuple(x % 12 for x in best)


def prime_form(s: Iterable[int]) -> tuple[int, ...]:
    """Forma prima (classe Tn/TnI), com origem em 0."""
    p = pc_set(s)
    if not p:
        return ()

    def zeroed(t: tuple[int, ...]) -> tuple[int, ...]:
        return tuple((x - t[0]) % 12 for x in t)

    a = zeroed(normal_form(p))
    b = zeroed(normal_form(invert_set(p)))
    return min(a, b)


def transpositional_symmetries(s: Iterable[int]) -> list[int]:
    """Valores k (0..11) com T_k(S) = S. Ex.: aumentada -> [0,4,8]."""
    p = pc_set(s)
    return [k for k in range(12) if transpose_set(p, k) == p]


def inversional_symmetries(s: Iterable[int]) -> list[int]:
    """Indices k com T_k I(S) = S (I_k(x) = k - x)."""
    p = pc_set(s)
    return [k for k in range(12) if pc_set((k - x) % 12 for x in p) == p]
