import pytest

from core.hardware.device import select_device, torch_available

needs_torch = pytest.mark.skipif(not torch_available(), reason="PyTorch não instalado")


def _cuda() -> bool:
    if not torch_available():
        return False
    import torch

    return torch.cuda.is_available()


def test_cpu_always_selectable():
    assert select_device("cpu") == "cpu"


def test_device_is_known():
    assert select_device() in {"cpu", "cuda"}


@needs_torch
def test_matmul_benchmark_cpu_counts_flops():
    from core.hardware.device import benchmark_matmul

    r = benchmark_matmul(n=128, device="cpu", repeats=2)
    assert r.n == 128 and r.seconds > 0 and r.tflops > 0 and r.peak_mib is None


@pytest.mark.skipif(not _cuda(), reason="sem CUDA")
def test_cuda_matches_cpu_and_reports_vram():
    import torch

    from core.hardware.device import benchmark_matmul, gpu_info

    info = gpu_info()
    assert info is not None and info.total_mib > 0 and 0 < info.free_mib <= info.total_mib
    g = torch.Generator().manual_seed(1)
    a, b = torch.randn(256, 256, generator=g), torch.randn(256, 256, generator=g)
    torch.testing.assert_close((a.cuda() @ b.cuda()).cpu(), a @ b, rtol=1e-3, atol=1e-3)
    r = benchmark_matmul(n=512, device="cuda", repeats=2)
    # A, B e C em float32 residem juntos no pico
    assert r.peak_mib is not None and r.peak_mib >= 3 * 512 * 512 * 4 / 2**20 - 0.1
