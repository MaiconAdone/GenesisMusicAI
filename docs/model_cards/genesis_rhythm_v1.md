# Model card — Genesis Rhythm v1

| Campo | Valor |
|---|---|
| Tarefa | prever o próximo intervalo entre ataques (IOI) da melodia, em semicolcheias (1..16) |
| Arquitetura | Transformer causal pré-LN, embeddings de posição aprendidos, contexto 256 |
| Configurações | `small`: d=128, 2 camadas, 4 cabeças, 433.808 parâmetros; `base`: d=256, 6 camadas, 4 cabeças, 4.813.072 parâmetros |
| Código | `engines/neural/rhythm_model.py`, `scripts/train_rhythm.py` |
| Dados | POP909 (MIT), melodia; frases separadas por pausa > 2 tempos; split por canção seed 0 (3.481/499/434 frases; 242.882/30.058/29.941 tokens) |
| Treino | AdamW (lr 3e-4, wd 0,1, β 0,9/0,95), aquecimento 1 época + cosseno, bf16 na GPU, clip 1,0, lote 64, early stopping (paciência 5) na validação |
| Hardware | RTX 3060 Laptop 6 GB; small 73 s, pico 247 MiB; base 97 s, pico 1.239 MiB |
| Checkpoints | `checkpoints/rhythm/genesis_rhythm_v1_{small,base}.pt` (fora do Git; `torch.load(weights_only=True)`) |

## Avaliação (teste, 28.216 tokens, posição ≥ 4)
| Modelo | bits/token | Perplexidade |
|---|---|---|
| Uniforme | 4,000 | 16,00 |
| Markov ordem 2 / 3 / 4 | 1,906 / 1,838 / 1,823 | 3,75 / 3,58 / 3,54 |
| **Transformer small** | **1,787** | **3,45** |
| Transformer base | 1,792 | 3,46 |

Ganho sobre Markov 4 (bootstrap pareado por frase, 2.000 reamostras): small 0,036 bit/token
(IC 95% 0,014–0,056); base 0,031 (0,008–0,054). Pequeno, mas o intervalo não inclui zero.

## Limitações
- O `base` sobreajusta a partir da época 9 (treino 1,65 vs validação 1,88 bits): 243 mil tokens
  são poucos para 4,8M parâmetros; não supera o `small`.
- Sem posição métrica explícita (compasso/tempo forte) nem condicionamento por harmonia.
- Ainda não usado pelo compositor (só avaliado). Estilo: pop chinês.
- Treino na GPU não é bit a bit determinístico (variação observada ≤ 0,0001 bit entre execuções);
  amostragem na CPU com a mesma seed é determinística (testado).

## Rollback
O modelo é opcional e não é carregado por nenhum caminho padrão; remover o checkpoint não afeta o
compositor.
