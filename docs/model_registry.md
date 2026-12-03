# Registro de modelos

Nenhum modelo neural treinado ou baixado até a v0.1.0. Modelos simbólicos em uso:

| Modelo | Tipo | Versão | Arquivo | Treinado? |
|---|---|---|---|---|
| Markov funcional | cadeia de Markov 1ª ordem, pesos heurísticos | 0.1.0 | `engines/harmonic/progression.py` | não |
| Markov harmônico POP909 | ordem 1 sobre graus, Lidstone (α na validação), por modo | 1 | `models/markov/pop909_harmony_v1.json` | sim — POP909 treino+validação (`scripts/train_markov.py`) |
| Genesis Rhythm v1 (small/base) | Transformer causal, 0,43M / 4,8M parâmetros | 1 | `checkpoints/rhythm/` (fora do Git) | sim — POP909 treino; card: `docs/model_cards/genesis_rhythm_v1.md` |
| Genesis Rhythm v2 (small_cond/base_cond) | Transformer causal condicionado (posição métrica, troca de acorde), 0,44M / 4,8M | 2 | `checkpoints/rhythm/` (fora do Git) | sim — POP909 treino; card: `docs/model_cards/genesis_rhythm_v2.md`; small_cond usado por `rhythm_model="neural"` |
| Gerador de motivos | amostragem ponderada de passos + células rítmicas | 0.1.0 | `engines/melody/motif.py` | não |

Bibliotecas neurais instaladas (sem pesos pré-treinados):

| Biblioteca | Versão | Licença | Uso |
|---|---|---|---|
| PyTorch | 2.11.0+cu128 | BSD-3-Clause | treino/inferência futuros (Fase 4) |

Hardware medido: RTX 3060 Laptop, 6 GB (~4,9 GB alocáveis) — ver `docs/project_status.md`.

Planejados (Fase 4): Genesis Melody (~10M), Harmony (~5M), Rhythm (~5M). Cada um exigirá model
card, dataset versionado, VRAM medida e rollback.
