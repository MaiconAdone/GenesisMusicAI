"""Diagnóstico de GPU/VRAM para a Fase 4: mede, não estima.

Uso:
  .venv\\Scripts\\python.exe scripts\\gpu_check.py [--n 4096] [--out outputs/diagnostics/gpu.json]
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.hardware.device import (
    benchmark_matmul,
    gpu_info,
    max_allocatable_mib,
    select_device,
    torch_available,
)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--n", type=int, default=4096, help="lado da matriz do benchmark")
    ap.add_argument("--repeats", type=int, default=10)
    ap.add_argument("--out", type=Path, default=ROOT / "outputs" / "diagnostics" / "gpu.json")
    args = ap.parse_args()

    report: dict = {"created_at": datetime.now(UTC).isoformat(timespec="seconds"),
                    "python": platform.python_version(), "torch": None}
    if not torch_available():
        report["error"] = "PyTorch não instalado"
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 1
    import torch

    report.update(torch=torch.__version__, cuda_build=torch.version.cuda,
                  cudnn=torch.backends.cudnn.version(), cuda_available=torch.cuda.is_available())
    info = gpu_info()
    report["gpu"] = asdict(info) if info else None
    bench = [benchmark_matmul(args.n, "float32", "cpu", max(1, args.repeats // 5)).as_dict()]
    if select_device() == "cuda":
        for dtype in ("float32", "float16", "bfloat16"):
            bench.append(benchmark_matmul(args.n, dtype, "cuda", args.repeats).as_dict())
        report["max_single_alloc_mib"] = max_allocatable_mib()
    report["matmul"] = bench
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"\nrelatório: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
