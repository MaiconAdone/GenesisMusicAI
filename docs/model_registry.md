# Registro de modelos

Nenhum modelo baixado; todos os pesos neurais foram treinados localmente (desde a v0.9).
Modelos em uso:

| Modelo | Tipo | Versão | Arquivo | Treinado? |
|---|---|---|---|---|
| Markov funcional | cadeia de Markov 1ª ordem, pesos heurísticos | 0.1.0 | `engines/harmonic/progression.py` | não |
| Markov harmônico POP909 | ordem 1 sobre graus, Lidstone (α na validação), por modo | 1 | `models/markov/pop909_harmony_v1.json` | sim — POP909 treino+validação (`scripts/train_markov.py`) |
| Genesis Rhythm v1 (small/base) | Transformer causal, 0,43M / 4,8M parâmetros | 1 | `checkpoints/rhythm/` (fora do Git) | sim — POP909 treino; card: `docs/model_cards/genesis_rhythm_v1.md` |
| Genesis Rhythm v2 (small_cond/base_cond) | Transformer causal condicionado (posição métrica, troca de acorde), 0,44M / 4,8M | 2 | `checkpoints/rhythm/` (fora do Git) | sim — POP909 treino; card: `docs/model_cards/genesis_rhythm_v2.md`; small_cond usado por `rhythm_model="neural"` |
| Genesis Rhythm v2 small (controle) | Transformer causal sem condições, 0,43M, treinado na rodada v2 | 2 | `checkpoints/rhythm/genesis_rhythm_v2_small.pt` (fora do Git) | sim — POP909 treino; controle da comparação no card v2; não usado pelo compositor |
| Gerador de motivos | amostragem ponderada de passos + células rítmicas | 0.1.0 | `engines/melody/motif.py` | não |

Checkpoints (fora do Git; SHA-256 para conferir a cópia local):

| Arquivo | Bytes | SHA-256 |
|---|---|---|
| `genesis_rhythm_v1_small.pt` | 1747401 | `0df480b87b5b66a971afd25e466d53873cf198cbf9544dbc5b2313ed153be908` |
| `genesis_rhythm_v1_base.pt` | 19282341 | `da3b04717274d8e78460ef9f3a02a4bf78472f9b77566af855d88f17c6173af7` |
| `genesis_rhythm_v2_small.pt` | 1747401 | `6e88bc111c779188af2d3d6c0c7f81c4833613fbd72dd68b0e42e7a057774c02` |
| `genesis_rhythm_v2_small_cond.pt` | 1765217 | `8738e9cf5a07761f6f07d2f22553ed60c63705f9515716de60d24599123935f3` |
| `genesis_rhythm_v2_base_cond.pt` | 19317291 | `898577b06d79c3c49fa176883541771e4ac824d76c2fdb517f20f1faaaea94d8` |

Bibliotecas neurais instaladas (sem pesos pré-treinados):

| Biblioteca | Versão | Licença | Uso |
|---|---|---|---|
| PyTorch | 2.11.0+cu128 | BSD-3-Clause | treino/inferência futuros (Fase 4) |

Hardware medido: RTX 3060 Laptop, 6 GB (~4,9 GB alocáveis) — ver `docs/project_status.md`.

Planejados (Fase 4): Genesis Melody (~10M), Harmony (~5M), Rhythm (~5M). Cada um exigirá model
card, dataset versionado, VRAM medida e rollback.
