# Genesis Music AI

IA musical neuro-simbólica local. Estado atual: **v0.17.0** — núcleo científico (Fase 1),
compositor algorítmico determinístico (modulação, P/L/R, contramelodia), MusicXML/FLAC/MP3 e
memória SQLite com avaliação humana. PyTorch CUDA (opcional, `setup.ps1 -Gpu`); primeiro modelo neural:
Genesis Rhythm v2 (Transformer condicionado em métrica e harmonia; `--rhythm-model neural`).

## Uso rápido (PowerShell)
```powershell
.\setup.ps1                      # cria .venv (Python 3.12), instala e roda os testes
.\start.ps1 -Key D -Scale minor -Bpm 96 -Seed 42
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe scripts\compose.py --prompt "Peça de dois minutos em Lá menor com flauta, harpa e contrabaixo, clímax e resolução final"
```
Avaliar e consultar (memória em `memory/genesis.db`):
```powershell
.venv\Scripts\python.exe scripts\memory.py list
.venv\Scripts\python.exe scripts\memory.py rate <id> --overall 4 --melody 3 --decision approved --comment "bom clímax"
.venv\Scripts\python.exe scripts\memory.py prefs
```
Genesis Studio (interface local: biblioteca, compor, piano roll, ouvir e avaliar; requer Node.js
para compilar a interface na primeira vez):
```powershell
.\scripts\studio.ps1             # http://127.0.0.1:8765
```
Aba **A/B cego**: compara dois modelos (ritmo cells × neural, harmonia heuristic × pop909) em pares
com ordem sorteada; a chave só aparece depois do último par. Validar o Crítico só com essas notas:
`scripts\critic_validation.py --tag ab_blind`.
O parser é determinístico (sem LLM); o que o pedido menciona e ainda não é suportado aparece em
`request.unsupported` no manifesto.
Saída: `outputs/compositions/<key>_<scale>_seed<N>/` com `.mid`, `.wav`, `.gmr.json` e `manifest.json`
(parâmetros, progressão, métricas, recursos e SHA-256 dos arquivos).

## O que existe
| Módulo | Conteúdo |
|---|---|
| `scientific_core/mathematics/pitch.py` | MIDI↔Hz, N-EDO, cents, PC, Tₙ, Iₙ, quintas, SubV7, forma normal/prima, vetor intervalar, simetrias |
| `scientific_core/music_theory/` | 18 escalas/modos, 19 qualidades de acorde, campo harmônico, V7 secundário, SubV7, guide tones |
| `scientific_core/geometry/` | círculo cromático, ciclo de quintas, Tonnetz, P/L/R, distância e condução de vozes |
| `scientific_core/acoustics/` | série harmônica, síntese aditiva, batimentos, Lissajous, FFT/STFT, ADSR |
| `engines/rhythm` | ritmos euclidianos, polirritmia (MMC), swing, humanização |
| `engines/harmonic` | progressões funcionais (Markov), dominantes secundárias, SubV7 contextual |
| `engines/melody` | motivos, sequência, inversão, retrógrado, aumentação, variação rítmica, realização |
| `engines/tonal_navigation` | distância tonal, acordes-pivô, plano de modulação (pivô/direta) |
| `engines/transformation` | reharmonização neo-riemanniana P/L/R; reparo local de saltos (`repair.py`) |
| `engines/arrangement` | Arranjador: catálogo de instrumentos (extensão real, GM), formações prontas ("quarteto de cordas", "quinteto de metais"...), distribuição das partes por registro, oitavas sem cruzamento, dobras/afinamento pela tensão |
| `engines/counterpoint` | 1ª–5ª espécies (`florid.py`: passagem, bordadura, cambiata; `fourth.py`: síncopas e retardos; `fifth.py`: florido em colcheias): verificador de regras, cantus firmus, beam search (`scripts/counterpoint_lab.py [--species 2|3|4|5]`); contramelodia com "contraponto de 2ª–5ª espécie" ou "contraponto florido" no pedido |
| `engines/composer` | forma com curva de tensão, 4 faixas (melodia, cordas, baixo, bateria) |
| `engines/synthesis` | síntese própria NumPy; exportação MIDI (mido), WAV/FLAC/MP3/OGG (soundfile), stems e JSON |
| `engines/notation` | MusicXML 4.0 próprio com grafia enarmônica pelo acorde e leitor de validação |
| `engines/critic` | métricas objetivas, pontuação configurável (`score.py`) e validação contra notas humanas (`validation.py`, `scripts/critic_validation.py`) |
| `core/reasoning/nl_parser.py` | linguagem natural (PT/EN) → parâmetros de composição |
| `core/memory` | memória SQLite: composições, avaliações humanas, experimentos, preferências agregadas |
| `core/evaluation` | sessões A/B cegas (`blind_ab.py`): pares, ordem sorteada, chave só no servidor, teste do sinal |
| `api/server.py` | API FastAPI local (127.0.0.1) do Genesis Studio (`studio/`, `scripts/studio.ps1`) |
| `core/data` | leitor do POP909 (MIT): acordes, tonalidades, melodia; split por canção |
| `engines/probabilistic` | Markov aprendido (Lidstone), tokenização, `scripts/train_markov.py`; `--harmony-model pop909` |
| `engines/neural` | Genesis Rhythm v1/v2: Transformer causal de ritmo (PyTorch), condicionado em métrica e harmonia; `scripts/train_rhythm.py`, A/B cego em `scripts/ab_rhythm.py` |
| `core/brain` | Genesis Brain v0.1: máquina de estados, candidatos, Crítico no laço, recursos e preferências (`compose.py --brain`, `scripts/brain_bench.py`) |
| `core/hardware` | seleção de dispositivo, VRAM e benchmark medido (`scripts/gpu_check.py`) |
| `core/gmr` | Genesis Musical Representation v0.2.0 (Pydantic) |

Ver `ARCHITECTURE.md`, `ROADMAP.md` e `docs/project_status.md`.
