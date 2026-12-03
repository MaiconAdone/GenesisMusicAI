"""Diagnóstico de hardware para a camada neural (Fase 4).

PyTorch é dependência opcional: todas as funções funcionam (e informam a ausência) sem ele.
Nenhuma métrica é estimada: tudo é medido no dispositivo real.
"""

from __future__ import annotations

import importlib.util
import time
from dataclasses import asdict, dataclass

MIB = 1024 * 1024


def torch_available() -> bool:
    return importlib.util.find_spec("torch") is not None


def select_device(prefer: str = "cuda") -> str:
    """'cuda' se pedido e disponível; caso contrário 'cpu'."""
    if prefer == "cpu" or not torch_available():
        return "cpu"
    import torch

    return "cuda" if torch.cuda.is_available() else "cpu"


@dataclass(frozen=True)
class GpuInfo:
    name: str
    capability: str
    total_mib: float
    free_mib: float
    multiprocessors: int


def gpu_info(index: int = 0) -> GpuInfo | None:
    if select_device() != "cuda":
        return None
    import torch

    props = torch.cuda.get_device_properties(index)
    free, total = torch.cuda.mem_get_info(index)
    return GpuInfo(
        name=props.name,
        capability=f"{props.major}.{props.minor}",
        total_mib=round(total / MIB, 1),
        free_mib=round(free / MIB, 1),
        multiprocessors=props.multi_processor_count,
    )


@dataclass(frozen=True)
class MatmulResult:
    device: str
    dtype: str
    n: int
    repeats: int
    seconds: float
    tflops: float
    peak_mib: float | None

    def as_dict(self) -> dict:
        return asdict(self)


def benchmark_matmul(n: int = 2048, dtype: str = "float32", device: str = "cpu",
                     repeats: int = 10, seed: int = 0) -> MatmulResult:
    """Mede n×n @ n×n (2n³ FLOPs por produto); 1 aquecimento fora da medição."""
    import torch

    tdtype = getattr(torch, dtype)
    gen = torch.Generator(device="cpu").manual_seed(seed)
    a = torch.randn(n, n, generator=gen).to(device=device, dtype=tdtype)
    b = torch.randn(n, n, generator=gen).to(device=device, dtype=tdtype)
    cuda = device.startswith("cuda")
    if cuda:
        torch.cuda.reset_peak_memory_stats()
    (a @ b).sum().item()
    if cuda:
        torch.cuda.synchronize()
    t0 = time.perf_counter()
    for _ in range(repeats):
        c = a @ b
    if cuda:
        torch.cuda.synchronize()
    elapsed = time.perf_counter() - t0
    del c
    peak = round(torch.cuda.max_memory_allocated() / MIB, 1) if cuda else None
    return MatmulResult(device, dtype, n, repeats, round(elapsed, 4),
                        round(2 * n**3 * repeats / elapsed / 1e12, 3), peak)


def max_allocatable_mib(step_mib: int = 256, limit_mib: int | None = None) -> float:
    """Maior bloco único alocável (busca crescente em passos de `step_mib`) na GPU 0."""
    import torch

    if select_device() != "cuda":
        raise RuntimeError("CUDA indisponível")
    torch.cuda.empty_cache()
    free, _ = torch.cuda.mem_get_info()
    ceiling = limit_mib if limit_mib is not None else int(free / MIB)
    best = 0
    size = step_mib
    while size <= ceiling:
        try:
            t = torch.empty(size * MIB, dtype=torch.uint8, device="cuda")
        except torch.OutOfMemoryError:
            break
        del t
        best = size
        size += step_mib
    torch.cuda.empty_cache()
    return float(best)
