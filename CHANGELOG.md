# Changelog

## 0.20.1 — 2026-12-04
- Studio: seletor "Formação" no painel Compor. A lista vem de `/api/resources` (`ensembles`) e
  mostra os instrumentos da formação escolhida.
- A escolha vale nos dois modos (texto e parâmetros) e substitui os instrumentos citados no texto.
- API 0.2.0: `ComposeRequest.ensemble` aceita uma chave de formação; chave desconhecida dá 422.
  Com formação escolhida, a bateria só entra se o texto pedir.
- Parser: `asks_for_drums` passou a ser público.
- Teste de API: composição com formação, prioridade sobre o texto e reabertura por regeneração
  verificada. 267 testes.

## 0.20.0 — 2026-12-04
- Arranjador (`engines/arrangement`, Fase 2). Catálogo com 19 instrumentos: extensão em altura real,
  programa GM e polifonia. Fonte: orchestralibrary.com; as extensões escritas foram convertidas pela
  transposição. O baixo elétrico foi calculado da afinação, porque não está na fonte.
- Formações prontas: quarteto de cordas, trio com piano, quinteto de sopros, quinteto de metais e
  orquestra de câmara.
- Como o arranjo funciona:
  - As partes vão para os instrumentos sem inverter o registro (programação dinâmica).
  - Os deslocamentos de oitava são escolhidos em conjunto para evitar notas fora da extensão e
  cruzamentos.
  - Melodia e contramelodia mudam juntas de oitava.
  - A harmonia é reduzida a vozes (prioridade 3ª > 7ª > 5ª > fundamental) ou vai em bloco para um
  instrumento polifônico.
  - Nas seções com tensão ≥ 0,6, os instrumentos livres dobram a melodia. Nas seções com tensão
  < 0,3, as vozes internas são afinadas.
- Compositor: parâmetro `ensemble`. Sem ele, a saída e os ids são idênticos aos da v0.19.0
  (verificado).
- Crítico: métrica `instrumentation` (notas fora da extensão, faixas ativas por seção, correlação
  densidade × tensão) e a restrição `instrument_ranges_ok`.
- Parser 0.8.0:
  - Reconhece as formações prontas (PT/EN).
  - Com 3 ou mais instrumentos (4 com contramelodia), todos no catálogo, o arranjador distribui os
  instrumentos que antes ficavam "sem papel livre".
- 266 testes.
## 0.19.0 — 2026-12-04
- Nota sustentada da contramelodia contra a melodia que se move sob ela (item 19), nas espécies
  1–5. `core/gmr/timeline.attacks_between` lista os ataques da melodia enquanto a nota soa, marcando
  passagem/bordadura da própria melodia; `species.held_clash` aceita consonância, nota tratada pela
  melodia, dissonância entre notas do acorde (ex.: 4ª entre vozes superiores, 7ª do V7) e retardo
  depois do tempo forte (4ª/5ª). Motores 0.3.0 (5ª: 0.2.0) com `inner=` e `held_soft=`.
- Compositor: regra rígida; sem solução, a final é encurtada; depois a regra vira custo alto
  (`held_soft`); posições em que nenhuma altura evita o choque ficam sem a regra (`held_relaxed`).
  Nenhum segmento ficou sem a regra (`held_unchecked` = 0 em 1000 segmentos).
- 5ª espécie lê a melodia por colcheia (antes por semínima).
- Crítico: `held_clashes`/`held_points` (informativo). Verificador independente confere a mesma
  contagem com implementação própria. Choques medidos (40 composições por espécie): 1ª 24 %→10 %,
  2ª 26 %→8 %, 3ª 25 %→6 %, 4ª 15 %→3 %, 5ª 13 %→1 %. 253 testes.
- Exercícios estritos e composições sem contraponto: saída idêntica à v0.18.0 (verificado).
## 0.18.0 — 2026-12-04
- `engines/counterpoint/fifth.py`: contraponto de 5ª espécie (florido). Grade em colcheias; ritmo e
  alturas escolhidos juntos por uma busca em feixe sincronizada por posição. Mínimas, semínimas,
  pares de colcheias (no 2º/4º tempo, sempre por grau conjunto) e síncopas do tempo 3 com retardo
  (acima 7-6, 4-3, 9-8; abaixo 2-3). Dissonância só em semínima/colcheia de passagem ou bordadura.
  Nota sustentada consonante em cada tempo em que soa, salvo o retardo.
- Compositor: `counterpoint_species=5` (compasso inteiro por nota do cantus, como na 3ª). A nota
  final do segmento fica consonante com a melodia durante o compasso; quando não há altura possível,
  ela é encurtada até antes da primeira dissonância (`shortened_finals` no relatório).
- Crítico: verificação da 5ª espécie, `rhythm` (mínimas, semínimas, colcheias, síncopas),
  `suspensions` e `weak_dissonances`. Verificador independente estendido à 5ª espécie.
- Parser 0.7.0: "contraponto de 5ª espécie", "fifth species", "contraponto florido".
  `counterpoint_lab.py --species 5`. 248 testes.
## 0.17.1 — 2026-12-04 (correções da auditoria)
- Contramelodia avaliava a nota errada da melodia: `sounding()` pegava a primeira nota que cobria o
  instante e, por causa da folga do legato, devolvia a nota anterior em 68 % dos ataques. Novo
  `core/gmr/timeline.sounding_pitch` (nota de início mais recente ainda soando), usado pelo
  compositor e pelo Crítico. Consonância real nos ataques fortes antes da correção: 0,58–0,80
  (documentado como 1,0 desde a v0.4).
- Paralelas com o baixo medidas com a sonoridade imediatamente anterior ao ataque (o baixo pode
  mudar no meio de uma nota longa ou ligada); saltos e paralelas verificados também entre segmentos
  (`species.continues_from`; `prev=` nas buscas de todas as espécies). Motores de contraponto 0.2.0.
- `tests/scientific/test_counterpoint_independent.py`: verificador escrito sem importar
  `engines.counterpoint` (60 composições por espécie; detecta erro plantado).
- Id da composição passa a cobrir todos os parâmetros gravados (antes só título+seed+versão: Ré e
  Lá com a mesma seed tinham o mesmo id e a memória substituía o registro). `legacy_composition_id`
  mantém os ids antigos abríveis.
- `compose.py` não sobrescreve mais a pasta de outra composição com o mesmo slug; a de
  `a93edef64c6c` (sobrescrita) foi regenerada e conferida pela impressão digital.
- Studio/API: arquivo `.gmr.json` com id diferente do registro é ignorado (regenera); impressão
  digital conferida só sobre os parâmetros gravados no registro (`recorded_fingerprint`), o que
  elimina os 3 falsos "não verificado" causados por parâmetros acrescentados depois.
- Documentação: ARCHITECTURE (espécies 2–4, A/B cego), README, registro de modelos (v2_small,
  SHA-256), decision_log (GMR 0.2.0 retroativo). 233 testes.
## 0.17.0 — 2026-12-04
- `engines/counterpoint/fourth.py`: contraponto de 4ª espécie (síncopas). Ataque no tempo fraco
  ligado ao forte; dissonância só como retardo (acima 7-6, 4-3, 9-8; abaixo 2-3) resolvido por grau
  descendente; sem 5as/8as entre ataques fracos ou tempos fortes consecutivos; cadência frígia
  (subtônica quando o cantus chega à tônica por semitom); síncopa quebrada tolerada com custo alto
  (no estrito, no máximo metade).
- `florid.beam_search` aceita regras/custo plugáveis (saída da 2ª/3ª espécie idêntica, verificada).
- Compositor: `counterpoint_species=4`, com as ligaduras gravadas como uma nota só; Crítico
  reconstrói a grade e informa `suspensions` e `tie_ratio`.
- Parser 0.6.0: "contraponto de 4ª espécie" / "fourth species". `counterpoint_lab.py --species 4`
  (MIDI com ligaduras). 226 testes.
## 0.16.0 — 2026-12-03
- `engines/counterpoint/florid.py`: motor genérico de espécies medidas (`per` notas contra uma).
  3ª espécie (4:1): dissonância fraca como passagem, bordadura ou cambiata (2º tempo, chegada
  descendente, salto de 3ª para baixo, grau conjunto ascendente). `second.py` virou interface sobre
  ele com saída idêntica à v0.15.0 (verificado em 60 contrapontos estritos e 24 composições).
- Compositor: `counterpoint_species=3` (quatro semínimas por compasso contra a melodia real).
- Crítico: verificação genérica e `weak_dissonances` (passagem/bordadura/cambiata) na 3ª espécie.
- Parser 0.5.0: "contraponto de 3ª espécie" / "third species". `counterpoint_lab.py --species 3`.
  213 testes.
## 0.15.0 — 2026-12-03
- `engines/counterpoint/second.py`: contraponto de 2ª espécie (2:1) — verificador (tempo forte
  consonante, dissonância só como nota de passagem por grau conjunto na mesma direção, sem 5as/8as
  paralelas consecutivas nem entre tempos fortes; no modo estrito início perfeito, cláusula vera,
  fim na tônica, sem nota repetida/uníssono interno/5ª-8ª direta) e busca em feixe por seed.
- Compositor: `counterpoint_species` (1 = mínimas, padrão; 2 = semínimas contra a melodia real,
  incluindo a nota que soa no tempo fraco). Parâmetro omitido quando 1 (ids e impressões digitais
  antigos inalterados); id novo quando 2.
- Crítico: reverifica a 2ª espécie (com acordes vigentes) e informa `passing_tones`.
- Parser 0.4.0: "contraponto de 2ª espécie" / "second species". `counterpoint_lab.py --species 2`.
  200 testes.
## 0.14.0 — 2026-12-03
- `core/evaluation/blind_ab.py`: sessões A/B cegas — plano determinístico (`random.Random(seed)`:
  tonalidade, seed e ordem A/B por par), um fator por sessão (`rhythm_model`, `harmony_model`),
  chave só no servidor, teste do sinal exato, experimento registrado ao encerrar.
- Memória: schema 2 (tabela `ab_sessions`, migração aditiva); `rated(tag=...)`;
  `blinded_ids()` — composições de sessões abertas ficam fora da biblioteca e da API (403).
- API: `/api/ab/factors`, `/api/ab/sessions[/{id}]`, áudio por par/lado sem id, avaliação por par;
  `GENESIS_DB`/`GENESIS_OUT` para rodar com outro banco.
- Studio: aba "A/B cego" (criar sessão, ouvir A/B com pausa mútua, notas por lado, preferência,
  resultado com a chave). `critic_validation.py --tag ab_blind`. 180 testes.

## 0.13.0 — 2026-12-03
- Genesis Studio v0.1 (Fase 7). `api/server.py` (FastAPI, local): `/api/health`, `/api/resources`,
  `/api/compositions[/{id}]`, `/api/compositions/{id}/audio` (MP3), `/api/compositions/{id}/evaluations`,
  `/api/compose` (texto ou parâmetros; Brain opcional), `/api/experiments`, `/api/preferences`;
  serve `studio/dist`.
- `studio/` (React + TypeScript + Vite): biblioteca, compor, piano roll em canvas (regiões tonais,
  seções, cifras, bateria), reprodução com cursor sincronizado, avaliação 1–5 por critério,
  Crítico objetivo, painel de memória/recursos/experimentos.
- `engines/composer.params_from_dict`: reconstrói `CompositionParams` gravados na memória.
- `scripts/studio.ps1`; extra opcional `studio` no pyproject. 174 testes.

## 0.12.0 — 2026-12-03
- `engines/critic/validation.py` + `scripts/critic_validation.py`: Spearman (postos médios),
  p-valor por permutação e IC bootstrap entre objetivo/componentes do Crítico e notas humanas;
  status "insuficiente" abaixo de `min_n` (20). `GenesisMemory.rated()`.
- `engines/transformation/repair.py`: `smooth_leaps` (reparo local de saltos em tempos fracos,
  escala da região, id novo, original intacto; não se aplica com contramelodia).
- Brain: estado REPAIR (`BrainConfig.repair`, `compose.py --brain --repair`), candidatos com
  origem; desligado por padrão.
- `brain_bench.py --suite repair`: reparo × regeneração com o mesmo orçamento. 168 testes.

## 0.11.0 — 2026-12-03
- `core/brain/brain.py`: Genesis Brain v0.1 — máquina de estados explícita (INTERPRET → PLAN →
  GENERATE ⇄ EVALUATE → SELECT → RECORD → DONE) com transições validadas, trilha auditável,
  limites de candidatos/rodadas/tempo, candidatos com seeds derivadas e modelos alternados,
  falha de candidato isolada, preferências humanas da memória (n ≥ 3) como ajuste.
- `core/brain/resources.py`: Resource Manager (modelos harmônicos/rítmicos disponíveis e por quê).
- `engines/critic/score.py`: pontuação configurável (perfil com pesos e alvos), restrições como
  portão.
- `compose.py --brain [--candidates --rounds --time-budget]`; relatório do Brain no manifesto.
- `scripts/brain_bench.py`: 50 pedidos; ganho no objetivo +0,050 (IC 95% 0,037–0,066). 161 testes.

## 0.10.0 — 2026-12-03
- POP909: tempos fortes (`beat_midi.txt`) e trocas de acorde convertidos para tempos do MIDI
  (`seconds_to_beats`).
- Tokens `rhythm_phrases`: IOI + posição métrica + distância até a próxima troca de acorde.
- `ContextMarkov`: Markov com contexto arbitrário (baselines condicionados).
- Genesis Rhythm v2 (`conditioned=True`): small_cond 1,462 bits/token vs melhor Markov
  condicionado 1,761 (Δ 0,299, IC 95% 0,273–0,324). `sample_bars` com máscara de barra.
- Compositor: `rhythm_model="cells"|"neural"` (`--rhythm-model`), motivos com ≥ 3 notas;
  padrão inalterado. Memória agrega por `rhythm_model`.
- `scripts/ab_rhythm.py`: pares A/B cegos para avaliação humana. 151 testes.

## 0.9.0 — 2026-12-03
- Primeiro modelo neural: `engines/neural/rhythm_model.py` (Genesis Rhythm v1, Transformer causal;
  treino bf16, early stopping, avaliação por janela deslizante, amostragem com seed, checkpoint
  seguro com `weights_only`).
- Tokens de ritmo (IOI em semicolcheias) em `corpus_tokens.py`.
- `scripts/train_rhythm.py`: Markov ordens 0–4 × Transformer small/base nos mesmos tokens de teste,
  bootstrap pareado, relatório e registro na memória. Model card em `docs/model_cards/`.
- Teste: Transformer small 1,787 bits/token vs Markov 4 1,823 (Δ 0,036, IC 95% 0,014–0,056).
- 147 testes.

## 0.8.0 — 2026-12-03
- Dataset POP909 (MIT, 21,9 MB, SHA-256 registrado) em `datasets/raw/pop909/` (fora do Git).
- `core/data/pop909.py`: leitor de acordes (rótulos Harte → qualidades do projeto), tonalidades,
  melodia monofônica com mapa de andamentos; split determinístico por canção (80/10/10, seed 0).
- `engines/probabilistic/markov.py`: Markov de ordem k com Lidstone, entropia cruzada,
  perplexidade, α escolhido na validação. `corpus_tokens.py`: graus, acordes "ricos", intervalos
  e durações. `learned.py`: carrega tabelas JSON.
- `scripts/train_markov.py`: baseline Fase 3 → `models/markov/pop909_harmony_v1.json`, relatório
  e registro na tabela `experiments`.
- Compositor: `harmony_model="heuristic"|"pop909"` (`--harmony-model`); padrão inalterado.
  Memória agrega preferências também por `harmony_model`.
- 140 testes.

## 0.7.0 — 2026-12-03
- PyTorch 2.11.0+cu128 instalado no `.venv` (dependência opcional `neural`; `setup.ps1 -Gpu`).
- `core/hardware/device.py`: `select_device`, `gpu_info` (VRAM total/livre), `benchmark_matmul`
  (TFLOPS e pico de VRAM medidos), `max_allocatable_mib`.
- `scripts/gpu_check.py`: relatório em `outputs/diagnostics/gpu.json`.
- `tests/unit/test_hardware.py` (testes de CUDA pulados se não houver GPU). 122 testes.

## 0.6.0 — 2026-12-03
- `core/memory/store.py`: memória persistente SQLite (`memory/genesis.db`, schema v1 via
  `PRAGMA user_version`, chaves estrangeiras ativas, sem exclusões):
  composições (episódica: parâmetros, seed, versões, métricas, arquivos, características e impressão
  digital SHA-256 do conteúdo musical), avaliações humanas (notas 1–5 em 6 critérios, decisão
  aprovada/rejeitada/neutra, tags, comentário) e experimentos.
- `preference_summary`: média, n e taxa de aprovação por característica (tonalidade, escala, faixa
  de BPM, modulação, contraponto, polirritmia, bateria, P/L/R, instrumento melódico). Apenas
  estatística descritiva — armazenamento não é treinamento.
- `scripts/compose.py` registra cada composição na memória (`--no-memory`, `--db`).
- `scripts/memory.py`: `list`, `show <id|prefixo>`, `rate`, `prefs`, `stats`, `experiments`.
- 118 testes.

## 0.5.0 — 2026-12-03
- `engines/notation/musicxml.py` 0.1.0: exportação MusicXML 4.0 própria (sem music21):
  quantização 1/12 de tempo, acordes, pausas, ligaduras em barras e decomposição em figuras
  (pontuadas e tercinas), armadura por região tonal (mudança de armadura na modulação), marcas
  de seção, metrônomo, clave por tessitura, percussão sem altura. Grafia enarmônica consciente do
  acorde (terças sobrepostas a partir da fundamental; diminutos cromáticos como sensíveis; SubV7 e
  graus rebaixados com bemóis). Leitor para validação (roundtrip).
- Cifras do manifesto com grafia correta (`Eb7`, `Bbmaj7` em vez de `D#7`, `A#maj7`).
- Áudio via `soundfile` (libsndfile 1.2.2): WAV, FLAC, MP3 e OGG a partir de uma única renderização;
  stems WAV por faixa (somados reproduzem a mix). FFmpeg não é necessário.
- CLI: `--formats wav,flac,mp3,ogg,musicxml` (padrão wav,flac,mp3,musicxml) e `--stems`.
- Nova dependência: `soundfile>=0.12`.
- 108 testes.

## 0.4.0 — 2026-12-03
- `engines/counterpoint` 0.1.0: 1ª espécie (nota contra nota). Verificador de regras (consonância,
  5as/8as paralelas e diretas, cruzamento, uníssono interno, saltos proibidos, nota repetida,
  espaçamento, ≤3 imperfeitas paralelas, início perfeito, final em oitava, cláusula vera), gerador
  de cantus firmus (moldura tônica, final 2→1, saltos compensados, clímax único) e beam search
  determinística com diversidade de estados; modo `strict` (Fux) e `free` (contramelodia).
- Composer 0.4.0: contramelodia opcional (`counterpoint=True`) em mínimas abaixo da melodia,
  resolvida por seção com preferência por notas do acorde e proibição de paralelas com o baixo;
  RNG próprio (não altera as demais faixas).
- Crítico: reverificação da contramelodia (violações, consonância, movimento contrário, paralelas
  com o baixo) e restrição `counterpoint_ok`.
- Parser 0.3.0: "contraponto/contramelodia/contracanto"; instrumento extra assume a contramelodia.
- `scripts/counterpoint_lab.py`: cantus + contrapontos acima/abaixo → MIDI + relatório.
- 89 testes.

## 0.3.0 — 2026-12-03
- `engines/tonal_navigation` 0.1.0: distância entre tonalidades (notas comuns, ciclo de quintas),
  acordes-pivô com dupla função (preferência ii/IV na nova tonalidade), plano de modulação por pivô
  ou direta (V7 da nova tonalidade quando não há pivô).
- `engines/transformation` 0.1.0: reharmonização neo-riemanniana P/L/R (preserva início, cadência e
  acordes estruturais marcados).
- Composer 0.3.0: modulação na seção B (pivô → V7 → nova tônica → … → V7 da tonalidade principal),
  melodia na escala da região; A2 reharmonizado por P/L/R (prob. 0,3 padrão).
- GMR 0.2.0: `key_regions` (regiões tonais com tipo de modulação).
- Crítico: escala por região, evidência de modulação (`modulation_ok` = cadência autêntica V7→I na
  nova tonalidade), contagem de pivôs e substituições P/L/R.
- Parser 0.2.0: "modulação para X" e "reharmonização" agora suportados.
- Correção: V7 secundário não substitui mais acordes estruturais marcados (ex.: nova tônica).
- 72 testes.

## 0.2.0 — 2026-12-03
- `core/reasoning/nl_parser.py` v0.1.0: pedido em PT/EN → `CompositionParams` por regras auditáveis
  (tonalidade/modo, BPM ou termos de andamento, duração → compassos, forma e tensão, instrumentos
  → papéis GM, polirritmia, dominantes secundárias, SubV7, seed, título, bateria). Recursos pedidos e
  não suportados são listados em `unsupported`.
- Composer 0.2.0: instrumentos configuráveis por papel, bateria opcional, timbre derivado do programa
  GM, polirritmia real a:b entre harmonia (a ataques) e baixo (b ataques) em seções de tensão ≥ 0,6.
- `scripts/compose.py --prompt "..."`; o pedido, o que foi reconhecido e o não suportado vão para a
  GMR (`constraints.request`) e para o manifesto.
- 60 testes (20 novos).

## 0.1.0 — 2026-12-02
- Fase 0: diagnóstico, `.venv` (Python 3.12.10), caches em D:, `git init`, scripts `setup/start/diagnose.ps1`.
- Fase 1: `scientific_core` (pitch, scales, chords, tonal_geometry, signals).
- Engines: rhythm, harmonic, melody, composer, critic, synthesis.
- GMR v0.1.0 (Pydantic).
- 40 testes (scientific, unit, integration) passando; ruff limpo.
- Primeira composição: `outputs/compositions/D_minor_seed42/`.
