# Model card — Genesis Rhythm v2 (condicionado)

| Campo | Valor |
|---|---|
| Tarefa | prever o próximo intervalo entre ataques (IOI, semicolcheias 1..16) da melodia |
| Condições (nota atual) | posição métrica 0..15 (a partir dos tempos fortes anotados) e semicolcheias até a próxima troca de acorde 0..16 |
| Arquitetura | Transformer causal pré-LN; embeddings de token + posição na sequência + posição métrica + distância harmônica (somados) |
| Configurações | `small_cond`: d=128, 2 camadas, 438.032 parâmetros (**usado pelo compositor**); `base_cond`: d=256, 6 camadas, 4.821.520 |
| Código | `engines/neural/rhythm_model.py`, `scripts/train_rhythm.py` |
| Dados | POP909 (MIT), mesmo split da v1 (3.481/499/434 frases); posição métrica consistente com os IOIs em 98,1% das transições (amostra de 200 canções) |
| Treino | igual à v1 (AdamW, cosseno, bf16, early stopping); small_cond 114 s / 247 MiB; base_cond 103 s / 1.239 MiB (melhor época 8) |
| Checkpoints | `checkpoints/rhythm/genesis_rhythm_v2_{small,small_cond,base_cond}.pt` (fora do Git) |

## Avaliação (teste, 28.216 tokens, posição ≥ 4), bits/token
| Modelo | bits | Perplexidade |
|---|---|---|
| Markov 4 (só IOIs) | 1,823 | 3,54 |
| Melhor Markov condicionado (ordem 2 + posição) | 1,761 | 3,39 |
| Markov 2 + posição + acorde | 1,780 | 3,43 |
| Transformer small (v1, sem condições) | 1,787 | 3,45 |
| **Transformer small_cond** | **1,462** | **2,76** |
| Transformer base_cond | 1,429 | 2,69 |

Bootstrap pareado por frase (2.000 reamostras, IC 95%):
- Markov 2+posição − small_cond: **0,299** (0,273–0,324)
- small (v1) − small_cond: 0,325 (0,297–0,354)
- Markov 2+posição − small (v1): −0,026 (−0,057–0,004) → v1 **não** supera o melhor Markov
  condicionado.

## Uso no compositor
`CompositionParams(rhythm_model="neural")` / `compose.py --rhythm-model neural`: amostra 8
compassos 4/4 na CPU (seed = seed + 104729), com máscara que impede notas atravessarem a barra, e
usa os 2 primeiros com ≥ 3 ataques como ritmos dos motivos A e B. Em 200 seeds: 172 células
distintas em 400 motivos (vs 6 células fixas), 3–12 notas por motivo.

## Limitações
- As fronteiras de acorde do POP909 foram anotadas sobre a mesma gravação da melodia; o ganho da
  condição harmônica pode ser otimista em relação a harmonias geradas pelo compositor.
- Sem ablação posição-só no Transformer (o Markov indica que a posição carrega a maior parte).
- Compassos de 3 ou 6 tempos (~5% do corpus) são tratados como 4/4 (posição módulo 16).
- Perplexidade ≠ qualidade: a preferência de ouvintes ainda não foi medida (ver A/B abaixo).
- `base_cond` sobreajusta após a época 8.

## Avaliação humana pendente
`scripts/ab_rhythm.py` gera pares cegos (`outputs/ab/rhythm_v2/par_n/{A,B}.mp3`) células × neural
e registra as composições na memória; avaliações via `scripts/memory.py rate`.

## Rollback
Opcional; o padrão do compositor continua `rhythm_model="cells"`.
