# Status do projeto

## 2026-12-04 — v0.20.1: formação no Studio
- `pytest`: **267 passed**; `ruff`: limpo; `npm run build`: ok.
- Verificado na interface com banco temporário (`GENESIS_DB` no scratchpad, nunca no banco real):
  "Quarteto de cordas" no modo texto gerou as faixas Violin, Violin, Viola e Cello, sem bateria.
  Nenhum erro no console.

## 2026-12-04 — v0.20.0: arranjador (instrumentação)
- `pytest`: **266 passed**; `ruff`: limpo.
- Varredura: 60 composições por formação (30 seeds × com/sem contramelodia; espécies 1–5; 4
  tonalidades; menor a cada 3 seeds; modulação nas seeds ímpares).

  | Formação | fora da extensão | restrições violadas | notas dobradas de oitava | corr. densidade × tensão |
  |---|---|---|---|---|
  | quarteto de cordas | 0 | 0 | 2 (voz 1) | 0,44 |
  | trio com piano | 0 | 0 | 0 | 0 |
  | quinteto de sopros | 0 | 0 | 5 (voz 1) | 0,88 |
  | quinteto de metais | 0 | 0 | 534 (melodia 112, só sem contramelodia; voz 271; baixo 151) | 0,88 |
  | orquestra de câmara | 0 | 0 | 162 (baixo) | 0,99 |

- Antes da regra "melodia e contramelodia mudam juntas de oitava", o quinteto de metais tinha 8 de
  30 composições com contramelodia que violavam o contraponto: o trompete não alcança a melodia
  aguda, e dobrar notas isoladas do cantus firmus criava 5ª/8ª diretas e cruzamentos. Hoje, nenhuma
  nota da melodia ou da contramelodia é dobrada quando há contramelodia.
- Trio com piano: correlação 0, porque a harmonia vai em bloco ao piano e não há instrumento livre
  para dobrar nem vozes para afinar.
- Compatibilidade: composições sem `ensemble` são idênticas à v0.19.0. Comparamos o id e o hash das
  faixas de 18 composições com o HEAD anterior num worktree.
- Tempo: ~0,1 s por composição com arranjo (inclui avaliação).
- Limitações:
  - Extensões de uma única fonte, sem "região confortável".
  - Sem articulação, dinâmica por instrumento ou idiomatismo (respiração, cordas duplas).
  - Notas dobradas de oitava nas vozes e no baixo podem gerar saltos.
  - Não avaliado por ouvido.
## 2026-12-04 — v0.19.0: nota sustentada contra a melodia (espécies 1–5)
- `pytest`: **253 passed**; `ruff`: limpo.
- Métrica (`held_clashes`): ataques da melodia sob uma nota sustentada da contramelodia que chocam
  com ela, aceitando consonância, passagem/bordadura da melodia (chega e sai por grau), dissonância
  entre duas notas do acorde vigente e retardo 2-3 depois do tempo forte (4ª/5ª). Mesma métrica
  aplicada à v0.18.0 num worktree temporário (40 composições por espécie, 4 tonalidades/modos × 10
  seeds):

  | Espécie | v0.18.0 | v0.19.0 |
  |---|---|---|
  | 1ª | 768/3174 (24 %) | 319/3143 (10 %) |
  | 2ª | 419/1590 (26 %) | 124/1553 (8 %) |
  | 3ª | 484/1955 (25 %) | 110/1811 (6 %) |
  | 4ª | 439/2910 (15 %) | 88/2766 (3 %) |
  | 5ª | 360/2741 (13 %) | 34/2848 (1 %) |

- Por que não chega a zero: em algumas posições a melodia salta por várias notas fora do acorde
  dentro do mesmo tempo e nenhuma altura evita o choque (1ª espécie: 142 de 2240 posições; 3ª: 27;
  demais ≤ 1); nessas a regra é retirada. Segmentos resolvidos com a regra como custo (`held_soft`):
  1ª 78/200, 2ª 90/200, 3ª 56/200, 4ª 62/200, 5ª 25/200. Finais encurtadas: 21, 25, 46, 25 e 63
  de 200. Nenhum segmento sem solução e nenhum sem a regra.
- Crítico: 0 violações das demais regras, consonância 1,0 nos ataques fortes e 0 paralelas com o
  baixo nas 200 composições; o verificador independente e o Crítico contam os mesmos choques em
  cada composição do teste.
- Compatibilidade: exercícios estritos (5 espécies) e composições sem contraponto idênticos à
  v0.18.0 (hash dos estritos e impressões digitais comparados). As contramelodias mudam; as duas
  composições com contraponto da memória abrem pelos próprios arquivos.
- Tempo: 0,03–0,07 s por composição nas espécies 1–4; 0,36 s na 5ª (era 0,22 s).
- Limitações: a melodia é tratada como dada (o contraponto não a altera); a dissonância entre
  notas do acorde é aceita sem olhar a resolução; não avaliado por ouvido.
## 2026-12-04 — v0.18.0: contraponto de 5ª espécie
- `pytest`: **248 passed**; `ruff`: limpo.
- Estrito: 480/480 cantus válidos (8 modos × 30 seeds × 2 lados), ~0,2 s por contraponto;
  2696 mínimas, 3563 semínimas, 1698 colcheias, 1853 síncopas, 1196 retardos. Cada contraponto do
  teste usa pelo menos 3 valores rítmicos. Exemplo de Ré menor (`counterpoint_lab.py --seed 3
  --length 8 --species 5`) conferido à mão: 7-6 acima (Lá#4 sobre Dó4 → Lá4) e 9-10 abaixo (Lá#2
  sob Dó4 → Lá2), passagem Ré5–Dó5–Lá#4.
- Compositor: 40 composições (4 tonalidades/modos × 10 seeds): 0 violações no Crítico, 0 segmentos
  sem solução, 0 paralelas com o baixo, 0 erros no verificador independente; 681 mínimas, 1082
  semínimas, 528 colcheias, 243 síncopas, 113 retardos, 360 passagens e 209 bordaduras; movimento
  contrário médio 0,49; ~0,22 s por composição. 77 de 200 finais de segmento foram encurtadas (a
  melodia continua por baixo e nenhuma altura é consonante com todas as notas).
- Achado ao verificar notas sustentadas: nas espécies 1–4 as regras clássicas olham só os ataques
  (o cantus clássico não se move dentro da nota), mas a melodia real se move. Pontos de tempo em
  que a nota sustentada da contramelodia fica dissonante com a melodia (40 composições por
  espécie; na 4ª inclui retardos legítimos): 1ª 774/2240, 2ª 57/200 (só finais de segmento), 3ª
  173/600, 4ª 273/1520. Na 5ª a regra cobre esses pontos (só retardos restam). Item 19 do roadmap.
- Limitações: sem cambiata, sem resolução ornamentada do retardo, sem pausa inicial; colcheias só
  em pares; a voz dada é lida por semínima (notas da melodia entre tempos não entram nas regras);
  não avaliado por ouvido.
## 2026-12-04 — v0.17.1: auditoria e correções
- `pytest`: **233 passed**; `ruff`: limpo.
- Auditoria de tudo até a v0.17.0. Conferido sem problema: nada indevido no Git, determinismo com
  PYTHONHASHSEED diferente, aleatoriedade isolada, contagens históricas de testes (89, 118, 147,
  168 reproduzidas em worktree), ρ = −0,845 (p = 0,068) reproduzido, licença do POP909, sem módulos
  vazios, caminhos da API seguros.
- **Correção de afirmação anterior:** "consonância 100%" da contramelodia (v0.4–v0.17) era medida
  contra a nota errada da melodia (a anterior, em 68 % dos ataques). Medida contra a nota que soa,
  a consonância nos ataques fortes era 0,58–0,80. Depois da correção: verificador independente com
  0 erros em 60 composições por espécie (1ª–4ª, 3 tonalidades com modulação × 5 seeds); varredura
  de 160 composições (4 espécies × 4 tonalidades × 10 seeds): 0 violações no Crítico, 0 segmentos
  sem solução.
- **Correção de hipótese anterior:** as 3 impressões digitais divergentes (bfc0c3a95248,
  a93edef64c6c, 5545858a6ee2) não vinham de reparo do Brain, e sim de parâmetros acrescentados
  depois (rhythm_*, harmony_model) e, na a93edef64c6c, de arquivo sobrescrito por outra composição.
  Agora as 11 composições da memória abrem com id correto e verificadas (conferido numa cópia do
  banco).
- Ids: seed 42 em Ré, Lá, 140 bpm ou com contraponto davam o mesmo id (`ea55dcfd92c0`); a memória
  substituía o registro em silêncio. Sem perda real: as 6 avaliações foram feitas depois da última
  substituição de cada registro.
- Dados reais: backup `outputs/backups/genesis_2026-12-04_pre_restore.db`; só `files_json` e
  `updated_at` da a93edef64c6c foram alterados.
- Saída das contramelodias muda (correção); sem contraponto, idêntica. COMPOSER_VERSION mantida
  (0.4.0): a mudança fica registrada nas versões dos motores de contraponto (0.2.0) gravadas na
  proveniência.
## 2026-12-04 — v0.17.0: contraponto de 4ª espécie
- `pytest`: **226 passed**; `ruff`: limpo.
- Estrito: 480/480 cantus válidos (8 modos × 30 seeds × 2 lados), 85 % das síncopas ligadas,
  1953 retardos. Sem a quebra de síncopa, 72 casos eram insolúveis (ex.: abaixo de Fá–Ré–Dó, o
  retardo 2-3 exigiria Dó preparado sob Fá, uma 4ª); sem a cadência frígia, nenhum caso frígio
  passava. Exemplo de Ré menor (`counterpoint_lab.py --seed 3 --length 8 --species 4`) conferido
  à mão: 7-6, 4-3 e 9-8 acima; 2-3 abaixo.
- Compositor: 60 composições com contramelodia de 4ª espécie: satisfação 1,0, 0 violações, 0
  paralelas com o baixo, 599 retardos, taxa de ligadura média 0,65 (mín. 0,46). O Crítico detecta
  uma nota ligada corrompida.
- Saída da 2ª e 3ª espécies idêntica à v0.16.0 após a refatoração (40 contrapontos estritos e
  30 composições comparados).
- Limitações: começa com ataque no tempo forte (sem a pausa inicial clássica); a síncopa
  quebrada é tolerada (até metade no estrito); 4-5 abaixo não é aceito; não avaliado por ouvido.
## 2026-12-03 — v0.16.0: contraponto de 3ª espécie
- `pytest`: **213 passed**; `ruff`: limpo.
- Estrito 4:1 acima e abaixo: 480/480 cantus válidos (8 modos × 30 seeds × 2 lados), usando
  4768 passagens, 1557 bordaduras e 26 cambiatas; exemplos com passagem, bordadura e cambiata
  conferidos à mão nos testes; Ré menor (`counterpoint_lab.py --seed 3 --length 8 --species 3`)
  conferido à mão (Ré–Mi–Fá, Dó–Ré–Dó, Si♮–Dó#–Ré).
- Compositor: 60 composições com contramelodia de 3ª espécie: satisfação 1,0, 0 violações,
  0 paralelas com o baixo (1126 passagens, 567 bordaduras, 1 cambiata). O Crítico detecta uma
  semínima corrompida.
- Refatoração sem mudança de saída: a 2ª espécie produz exatamente os mesmos contrapontos
  e impressões digitais de antes.
- Limitações: cambiata quase não aparece no compositor (a melodia real muda dentro do compasso e
  raramente deixa o padrão consonante); movimento contrário menor que na 1ª/2ª espécie (≈ 0,2);
  dupla bordadura e 4ª/5ª espécies ainda não; não avaliado por ouvido.
## 2026-12-03 — v0.15.0: contraponto de 2ª espécie
- `pytest`: **200 passed**; `ruff`: limpo.
- Estrito: 2ª espécie acima e abaixo válida nos 350 casos do teste (7 modos × 25 seeds × 2 lados;
  varredura extra de 480 casos com 0 falhas), sempre com sensível → tônica e tempos fortes
  consonantes; o motor usa de fato dissonâncias de passagem. Exemplo conferido à mão
  (`counterpoint_lab.py --key D --scale minor --seed 3 --species 2`: Lá–Si♭–Dó, Ré–Mi–Fá, Dó–Dó#–Ré).
- Compositor: 60 composições (4 tonalidades/modulações × 15 seeds) com contramelodia de 2ª espécie:
  satisfação de restrições 1,0, 0 violações no Crítico, 0 paralelas perfeitas com o baixo.
  O Crítico detecta uma semínima corrompida. Peça de prova pelo pedido em texto: 107 notas,
  19 notas de passagem, movimento contrário 0,55 (gravada na memória como composição comum, sem
  avaliação: `c5a40687e9cc`).
- Compatibilidade: composições da memória real regeneram com o mesmo id e impressão digital que
  antes (3 com impressão divergente já divergiam na v0.14.0 — não é efeito desta mudança; causa
identificada na v0.17.1: parâmetros acrescentados depois e um arquivo sobrescrito).
- Limitações: 2ª espécie só na contramelodia (abaixo da melodia); a cadência estrita em modos
  menores usa o 6º grau elevado (menor melódica); paralelas entre tempos fortes são sempre
  proibidas (mesmo com salto de 4ª+ no fraco, que a regra clássica às vezes tolera); não avaliado
  por ouvido.
## 2026-12-03 — v0.14.0: A/B cego no Studio
- `pytest`: **180 passed**; `ruff`: limpo; `npm run build`: limpo.
- Testado (unidade/API): plano determinístico e ordem realmente sorteada (30 pares, A = pop909 em
  5–25), teste do sinal com valores conferidos à mão, sessão idempotente, nada que identifique o
  lado na visão pública da sessão aberta, notas inválidas recusadas antes de gravar qualquer lado,
  composições ocultas até o fim, chave revelada e experimento registrado ao encerrar, filtro
  `rated(tag="ab_blind")`.
- Verificado no navegador embutido **com banco temporário** (`GENESIS_DB`): sessão de 2 pares com
  ritmo neural criada em ~12 s (carrega o modelo), áudio A/B tocando com pausa mútua, biblioteca
  vazia durante a sessão, avaliação dos 2 pares pela interface, resultado conferido à mão
  (médias 3,5 × 3,5, preferências 1 × 1, "inconclusivo") e chave exibida; 0 erros no console.
- Migração da memória testada numa **cópia** do banco real: schema 1 → 2, 10 composições,
  6 avaliações e 5 experimentos preservados. As 6 avaliações antigas não têm a etiqueta
  `ab_blind`, então `critic_validation.py --tag ab_blind` hoje retorna n = 0.
- Limitações: um fator por sessão; "ouvido %" é só um aviso (não impede avaliar); uma pessoa
  avaliadora — resultados valem para o gosto dela; a seed da sessão, se consultada, permite
  reconstruir a ordem.

## 2026-12-03 — v0.13.0: Genesis Studio v0.1
- `pytest`: **174 passed**; `ruff`: limpo; `npm run build` (tsc estrito + Vite): limpo.
- `api/server.py` (FastAPI): saúde, recursos, biblioteca, abrir composição, áudio MP3, compor
  (texto ou parâmetros, com Brain opcional), avaliar, experimentos e preferências. 6 testes com
  TestClient em banco temporário (compor → abrir → áudio → avaliar; validação 422; regeneração).
- `params_from_dict`: as 10 composições da memória real regeneram com o mesmo id; no navegador, uma
  composição sem `.gmr.json` (A/B de ritmo neural) foi regenerada com impressão digital conferida.
- Interface (`studio/`, React 19 + TypeScript + Vite 7): verificada no navegador embutido — piano
  roll com regiões tonais, seções (cor = tensão), cifras com grafia enarmônica e bateria; reprodução
  com cursor sincronizado (3,95 s ↔ cursor no tempo correspondente) e busca por clique; trilhas
  ocultáveis; zoom; formulário de avaliação; Crítico objetivo com componentes; painel com
  memória, recursos, médias e experimentos. 0 erros no console.
- Não testado no navegador (para não gravar dados fictícios na memória real): envio de avaliação
  e compor pela interface — cobertos pelos testes da API.
- Limitações: sem edição de notas; sem waveform/Tone.js/Three.js; primeira reprodução de uma
  composição antiga renderiza o MP3 (alguns segundos); sem A/B cego na interface ainda; servidor
  sem autenticação (apenas 127.0.0.1).

## 2026-12-03 — v0.12.0: validação do Crítico e reparo local
- `pytest`: **168 passed**; `ruff`: limpo.
- Avaliações humanas na memória: 6 (3 pares A/B de ritmo; tags `ab_rhythm_v2`, `chave_aberta` —
  a chave foi aberta antes da avaliação, logo não são cegas).
- Validação (`scripts/critic_validation.py`, registrada como experimento): objetivo do Crítico ×
  nota geral, Spearman **ρ = −0,845**, p (permutação) = 0,068, n = 6 → **insuficiente**. O IC
  bootstrap com n = 6 é degenerado e não deve ser lido. Componentes: repetição motívica −0,78,
  tessitura −0,69, entropia +0,68, condução +0,29 (todos p > 0,13).
  Leitura: nada é conclusivo, mas não há nenhum indício de que o Crítico acompanhe a preferência
  desta pessoa avaliadora; por isso os pesos **não** foram ajustados e o Brain deve ser tratado
  como seletor por preferências declaradas, não por qualidade percebida.
- Reparo `smooth_leaps` (45 composições, 3 modos × 15 seeds): ~9,7 notas alteradas, graus
  conjuntos +0,075, objetivo +0,002 em média (−0,074 a +0,115), restrições 45/45.
- Reparo × regeneração, mesmo orçamento de 5 avaliações (50 pedidos,
  `outputs/experiments/brain_v0_2/repair_vs_regenerate.json`): melhor objetivo +0,004 (IC 95%
  0,001–0,007) a favor do reparo; o reparado vence em 36% dos pedidos, mas em média fica −0,011
  (IC −0,018 a −0,003) abaixo da sua origem. Ganho marginal → `repair=False` por padrão.

## 2026-12-03 — v0.11.0: Genesis Brain v0.1
- `pytest`: **161 passed**; `ruff`: limpo.
- Testado: sequência de estados e transição inválida, determinismo, parada por alvo e por tempo
  (relógio falso), modelo indisponível recusado, candidato com falha isolado, pedido em linguagem
  natural + registro na memória, bônus de preferência só com n ≥ 3 (valores conferidos à mão).
- Benchmark (`outputs/experiments/brain_v0_1/bench.json`; 5 tonalidades/modos × 10 seeds,
  8 candidatos, sem memória):

| Modo | Objetivo único | Objetivo Brain | Ganho (IC 95%) | Candidato 0 escolhido | s/pedido |
|---|---|---|---|---|---|
| só seeds | 0,809 | 0,852 | +0,044 (0,031–0,059) | 30% | 0,10 |
| seeds + modelos | 0,809 | 0,859 | +0,050 (0,037–0,066) | 24% | 0,51 |

- Leitura honesta: o ganho é **por construção** (o Brain escolhe pelo mesmo objetivo que é
  medido) e mede só preferências declaradas do Crítico, não qualidade percebida. A geração única
  nunca violou restrições (0/50), então o portão não foi exercido neste conjunto. Explorar modelos
  não difere significativamente de só variar seeds (ICs sobrepostos); o Crítico escolheu os 4 pares
  de modelos em proporções parecidas (14/14/12/10) — não há preferência objetiva clara.
- Próximo passo necessário: correlacionar o objetivo do Crítico com notas humanas (item 12).

## 2026-12-03 — v0.10.0: Genesis Rhythm v2 (métrica + harmonia) no compositor
- `pytest`: **151 passed**; `ruff`: limpo.
- Dados: tempos das linhas de `beat_midi.txt` = tempos do MIDI em 907/909 canções; 95% dos
  compassos com 4 tempos; posição métrica consistente com os IOIs em 98,1% das transições.
- Teste (28.216 tokens), bits/token: Markov 4 1,823; melhor Markov condicionado (ordem 2 +
  posição) **1,761**; Transformer v1 1,787; **small_cond 1,462**; base_cond 1,429.
- Bootstrap pareado: melhor Markov cond. − small_cond = 0,299 (IC 95% 0,273–0,324); Markov 2+pos −
  v1 = −0,026 (−0,057–0,004): o v1 não superava um Markov que conhece a posição métrica.
- Compositor (`--rhythm-model neural`): 200 seeds → 172 células distintas em 400 motivos, 3–12
  notas; restrições do crítico satisfeitas (testado). Um primeiro teste mostrou 9/80 motivos de
  nota única → regra de ≥ 3 notas por motivo.
- A/B cego gerado: `outputs/ab/rhythm_v2/par_{1,2,3}/{A,B}.mp3` (Dó maior, 100 BPM, seeds 1–3),
  registrado na memória; **0 avaliações humanas até agora**.
- Limitações: ver `docs/model_cards/genesis_rhythm_v2.md` (fronteiras de acorde anotadas sobre a
  mesma gravação; 3/4 e 6/8 tratados como 4/4; sem ablação posição-só).

## 2026-12-03 — v0.9.0: Genesis Rhythm v1 (primeiro modelo neural)
- `pytest`: **147 passed**; `ruff`: limpo.
- Tarefa: próximo IOI da melodia (semicolcheias 1..16), POP909, mesmo split da v0.8.
  ~99% dos IOIs caem exatamente na grade de semicolcheias (amostra de 300 canções).
- Teste (28.216 tokens, posição ≥ 4), bits/token: uniforme 4,000; Markov 0–4: 2,204 / 2,023 /
  1,906 / 1,838 / 1,823; **Transformer small (0,43M) 1,787**; base (4,8M) 1,792.
- Ganho sobre Markov 4 (bootstrap pareado por frase): small 0,036 (IC 95% 0,014–0,056); base 0,031
  (0,008–0,054). Pequeno (~2%), mas significativo. Duas execuções: small idêntico; base ±0,0001.
- Custo: small 73 s / 247 MiB VRAM; base 97 s / 1.239 MiB (early stopping na época 9 por
  sobreajuste). Model card: `docs/model_cards/genesis_rhythm_v1.md`.
- Limitações: modelo não integrado ao compositor; sem métrica/harmonia como entrada; corpus pequeno
  para 4,8M parâmetros; perplexidade ≠ qualidade musical.

## 2026-12-03 — v0.8.0: baseline Markov aprendido do POP909
- `pytest`: **140 passed**; `ruff`: limpo.
- Corpus: 909 canções, 124.805 segmentos de acorde (4.736 `N`), 307.357 notas de melodia, 0 falhas
  de leitura (365 MIDIs com mudança de andamento, tratadas por mapa de tempos). Leitura ~20 s.
- Split por canção 727/91/91 (seed 0). Perplexidade **no teste** (menor é melhor; mesmos tokens,
  a partir da 3ª posição; α e ε escolhidos na validação):

| Tarefa | Uniforme | Ordem 0 | Ordem 1 | Ordem 2 | Heurístico atual |
|---|---|---|---|---|---|
| Graus, maior (4.528 tokens) | 7,00 | 6,03 | 4,00 | **3,53** | 4,67 (ε=0,3) |
| Graus, menor (4.143) | 7,00 | 6,04 | 4,27 | **4,09** | 6,29 (ε=0,6) |
| Acorde raiz+qualidade, maior (5.397) | 144,0 | 15,9 | **11,2** | 12,8 | — |
| Acorde raiz+qualidade, menor (4.814) | 144,0 | 15,1 | **11,4** | 14,3 | — |
| Intervalo melódico (29.073) | 25,0 | 10,2 | 7,87 | **7,17** | — |
| Duração melódica (29.507) | 8,0 | 4,12 | 3,83 | **3,69** | — |

- Leitura: no POP909 o heurístico funcional quase não informa em menor (6,29 ≈ uniforme 7): o pop
  em menor usa muito ♭VII/♭VI (i–VI–VII), ausentes dos pesos T→S→D. Ordem 2 piora com vocabulário
  rico (esparsidade, 144 tokens). Integrado ao compositor: ordem 1 de graus (`pop909`), opcional.
- Verificado: 30 seeds × (Dó maior, Lá menor) × 2 modelos → todas as restrições satisfeitas.
  Exemplo: `outputs/compositions/A_minor_seed42_pop909/` (G7 = ♭VII aparece em Lá menor).
- Limitações: perplexidade mede previsão de pop chinês, não qualidade estética; alvo do modelo é o
  POP909 (estilo pop), não música erudita; tempos de tonalidade vêm do relógio do áudio; o Markov
  melódico ainda não gera melodias; a impressão digital da GMR muda por causa do novo parâmetro.

## 2026-12-03 — v0.7.0: PyTorch CUDA e VRAM medida
- `pytest`: **122 passed** (0 pulados: CUDA disponível); `ruff`: limpo.
- PyTorch 2.11.0+cu128, cuDNN 9.19, ~4,1 GB em `.venv`. Driver NVIDIA 621.24.
- GPU: RTX 3060 Laptop, capability 8.6, 30 SMs, 6143 MiB total, **5130 MiB livres** (resto usado
  por outros programas do Windows), **maior bloco único alocável 4864 MiB**.
- Multiplicação 4096×4096 (`outputs/diagnostics/gpu.json`): CPU fp32 0,39 TFLOPS; GPU fp32 7,18;
  fp16 27,29; bf16 27,31 TFLOPS (≈70× a CPU). Pico de VRAM 264 MiB (fp32).
- Consequência: orçamento realista ≈ 4–4,5 GB → modelos de até dezenas de milhões de parâmetros
  com treino em bf16; modelos grandes de áudio inviáveis localmente.
- Limitação: medições de um único processo, com outros programas ocupando ~1 GB de VRAM.

## 2026-12-03 — v0.6.0: memória SQLite e avaliação humana
- `pytest`: **118 passed**; `ruff`: limpo.
- Testado: idempotência do registro, prefixo de id (ambíguo é rejeitado), impressão digital igual
  para mesma seed em bancos diferentes, validação de notas/decisão/critério, chave estrangeira,
  recusa de schema mais novo, agregação de preferências com valores conferidos à mão, CLI ponta a
  ponta (compose → list → rate → show → prefs).
- Banco real `memory/genesis.db` com 2 composições de referência (`bfc0c3a95248` Ré menor seed 42;
  `a93edef64c6c` exemplo §23) e **0 avaliações** — nenhuma avaliação fictícia registrada.
- Limitações: um avaliador por vez (sem autenticação); preferências não alteram geração ainda;
  sem grafo de conhecimento nem memória semântica (§18); sem FAISS (não necessário).

## 2026-12-03 — v0.5.0: MusicXML, FLAC, MP3, OGG e stems
- `pytest`: **108 passed**; `ruff`: limpo.
- MusicXML: roundtrip exato (notas, ataques e durações quantizadas) em 6 composições completas
  (contramelodia + modulação + bateria); todos os compassos somam 4 tempos; mudança de armadura na
  região modulante; tercinas da polirritmia 3:2 com `time-modification`.
- Exemplo §23 (`outputs/compositions/prompt_D_minor_seed42/`): MusicXML com 4 partes e 1888 notas
  (0 compassos inválidos); WAV 42,7 MB, FLAC 5,4 MB, MP3 1,8 MB (242 s, 44,1 kHz, estéreo); stems;
  restrições 1,0. Composição 0,32 s; renderização + gravação 11,8 s; pico de alocação 899 MB
  (stems em float64).
- WAV e FLAC bit-idênticos após decodificação (testado).
- Limitações: notação sem dinâmicas/articulações/cifras `<harmony>`; uma voz por pauta (notas
  sobrepostas de durações diferentes são truncadas); MP3 com taxa padrão da libsndfile; não
  validado contra o XSD oficial nem aberto em MuseScore nesta sessão.

## 2026-12-03 — v0.4.0: contraponto de 1ª espécie e contramelodia
- `pytest`: **89 passed**; `ruff`: limpo.
- Contraponto estrito: 640/640 casos válidos (8 escalas × 40 seeds × acima/abaixo, cantus de 8–14
  notas) — 0 violações no verificador completo; ~9 ms por contraponto.
- Contramelodia no compositor: 200/200 composições (5 tonalidades/modos × 40 seeds, com e sem
  modulação) com 0 violações, consonância 100% (medida errada, contra a nota anterior da melodia;
  real 0,58–0,80 — corrigido na v0.17.1), 0 paralelas perfeitas com o baixo; movimento
  contrário médio 0,46; +~0,03 s por composição.
- Exemplo §23 + "contraponto" e clarinete (`outputs/compositions/prompt_D_minor_seed42/`): 4 faixas
  (Piano, Strings, Cello, Clarinet), 168 notas de contramelodia em 5 segmentos, todas as restrições
  1,0 (incl. `counterpoint_ok`, `modulation_ok`), MIDI 1903/1903, nenhum item não atendido.
- Lab: `outputs/counterpoint/D_minor_seed3/` (cantus + contrapontos acima/abaixo, 0 violações).
- Limitações: só 1ª espécie; contramelodia não verifica cruzamento com as cordas (harmonia);
  espaçamento > 10ª com a melodia é custo, não proibição, no modo free.

## 2026-12-03 — v0.3.0: modulação e reharmonização P/L/R
- `pytest`: **72 passed**; `ruff`: limpo. Modulação validada em 6 pares de tonalidades × 8 seeds
  (relativas, vizinhas, homônimas relativas, distante sem pivô C→F#): 100% das restrições.
- Exemplo §23 regenerado (`outputs/compositions/prompt_D_minor_seed42/`), agora sem itens não
  atendidos: Ré menor → Fá maior (compassos 36–59, pivô Gm = iv/ii, cadência C7→Fmaj7) → Ré menor.
  Restrições 1,0 (incl. `modulation_ok`); MIDI 1735/1735; notas de acorde em tempo forte 1,0;
  na escala da região 0,897; 24 acordes distintos; 15 V7 secundários, 12 SubV7, 4 P/L/R;
  condução média 2,72 st; 242 s, RMS −16,53 dBFS; composição 0,11 s, render 5,7 s.

## 2026-12-03 — v0.2.0: pedido em linguagem natural
- `pytest`: **60 passed**; `ruff`: limpo.
- Exemplo do MASTER_PROMPT §23 → `outputs/compositions/prompt_D_minor_seed42/`:
  Ré menor, 96 BPM, 96 compassos (intro 12, A 24, B 24, A2 24, outro 12), duração-alvo 240 s,
  obtida 240 s (+2 s de cauda no WAV). Faixas: Piano (melodia, 373 notas), Strings (harmonia, 1056),
  Cello (baixo, 312); sem bateria. 3:2 entre cordas (tercinas) e violoncelo (semínimas) no clímax.
- Métricas: restrições 1,0; MIDI 1741/1741 notas; notas de acorde em tempo forte 1,0; na escala 0,90;
  21 acordes distintos; 17 dominantes secundárias; 15 SubV7; correlação tensão × dinâmica 0,996;
  RMS −15,77 dBFS. Composição 0,11 s; renderização 6,4 s; pico 450 MB; sem GPU.
- **Não atendido:** modulação para Fá maior (declarado em `request.unsupported`; próximo item do roadmap).

## 2026-12-02 — v0.1.0

## Evidências
- `pytest`: **40 passed** (scientific, unit, integration). `ruff check .`: limpo.
- Teste de 40 seeds × 5 escalas × 7 tonalidades: 100% das restrições explícitas; 0 saltos > oitava;
  100% de notas de acorde em tempos fortes; SubV7 sempre resolve meio-tom abaixo.
- Reprodutibilidade: duas execuções com seed 42 geram MIDI com SHA-256 idêntico.

## Primeira composição — `outputs/compositions/D_minor_seed42/`
Ré menor, 96 BPM, 32 compassos (intro 4, A 8, B 8, A2 8, outro 4), 4 faixas, 1013 notas, 82 s.

Progressão: `Dm A7 D#7 Dm | Dm7 E7 A7 Dm7 Em7b5 A7 D#7 Dm7 | A#maj7 Gm7 Dm7 D7 Gm7 E7 A7 A7 | Dm7 E7 A7 Dm7 Fmaj7 Gm7 D#7 Dm7 | Dm E7 A7 Dm`
(D#7/A#maj7 = Eb7/Bbmaj7 — grafia enarmônica ainda só com sustenidos).

| Métrica | Valor |
|---|---|
| MIDI roundtrip | 1013/1013 notas — válido |
| Restrições | 1,0 |
| Melodia: na escala / notas de acorde em tempo forte | 0,968 / 1,0 |
| Entropia de PCs da melodia | 2,914 bits |
| Graus conjuntos / intervalo médio | 0,395 / 3,0 st |
| Repetição motívica | 0,312 |
| Dominantes secundárias / SubV7 | 5 / 3 |
| Condução média entre tríades | 2,97 st |
| Correlação tensão × dinâmica | 0,996 |
| Áudio | 82,0 s, 44,1 kHz estéreo 16 bit, pico −1 dBFS, RMS −19,24 dBFS |

## Recursos medidos
Composição 0,07 s; renderização WAV 4,2–10,7 s (CPU); pico de alocação Python 153 MB; GPU não usada.

## Limitações conhecidas
- Sem modulação, contraponto real, reharmonização P/L/R no compositor, MusicXML, MP3/FLAC.
- Grafia enarmônica só com sustenidos; timbres aditivos simples; sem reverb/mixagem real.
- Pesos de Markov heurísticos; sem aprendizado; sem avaliação humana ainda.
- Melodia com baixa proporção de graus conjuntos (0,40) — candidato a ajuste.
- Linguagem natural ainda não interpretada (entrada por parâmetros).
