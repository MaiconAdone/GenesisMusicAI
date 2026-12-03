# Instalação no Windows

Pré-requisito: Python 3.12 (`py -3.12`). Tudo fica em `D:\GenesisMusicAI`.

```powershell
Set-Location D:\GenesisMusicAI
.\setup.ps1        # venv, dependências (cache pip em .cache\pip), pip install -e ., testes
.\start.ps1        # gera composição padrão (Ré menor, seed 42)
.\diagnose.ps1     # diagnóstico somente leitura
```

Dependências atuais: numpy 2.5.5, scipy 1.18.1, mido 1.3.3, pydantic 2.14.4, pytest 9.2.0, ruff 0.17.6.

Opcionais futuros (requerem autorização): FFmpeg (MP3/FLAC), PyTorch CUDA (Fase 4), music21 (MusicXML).
