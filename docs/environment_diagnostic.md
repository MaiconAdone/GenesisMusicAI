# Diagnóstico do ambiente — 2026-12-02

| Item | Resultado |
|---|---|
| SO | Windows 11 Home Single Language |
| CPU | AMD Ryzen 7 5800H |
| RAM | 31,4 GB |
| GPU | NVIDIA GeForce RTX 3060 Laptop, 6144 MiB, driver 621.24, CUDA UMD 13.5 |
| Disco D: | 160,6 GB usados / 315,7 GB livres |
| Python | 3.14 e 3.12.10 instalados; **3.11 ausente** → venv criado com 3.12.10 |
| Git | 2.55.0 |
| Node / npm | 24.19.0 / 11.17.0 |
| VS Code | 1.149.0 |
| FFmpeg | **não instalado** (MP3/FLAC adiados) |
| WSL2 | ativo (distribuição padrão kali-linux) |
| Estado anterior de `D:\GenesisMusicAI` | apenas `MASTER_PROMPT.md`; nenhum ZIP extraído encontrado |

## Ações executadas
- `.venv` em `D:\GenesisMusicAI\.venv` (Python 3.12.10); cache pip em `D:\GenesisMusicAI\.cache\pip`.
- `git init -b main` (sem commit ainda).
- Nenhum driver, configuração global ou outro projeto foi alterado.

## Pendências (requerem autorização)
- PyTorch + CUDA (~2,5 GB de download) — necessário só na Fase 4.
- ~~FFmpeg (exportação MP3/FLAC).~~ Dispensado na v0.5.0: soundfile/libsndfile grava FLAC e MP3.
- Python 3.11, se for exigência estrita (3.12 é compatível com toda a stack atual).

Reexecutar: `.\diagnose.ps1`.
