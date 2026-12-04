# Arquitetura

Dependências fluem em um único sentido (sem ciclos):

```
scientific_core  (matemática, teoria, geometria, acústica — puro, sem estado)
      ↑
engines          (rhythm, harmonic, melody, critic, synthesis, composer)
      ↑
core/gmr         (schema compartilhado; importado por composer/critic/synthesis)
      ↑
core/brain, core/memory
      ↑
scripts, api (FastAPI)  ←  studio (React/TS, só via HTTP)
```

## Camadas do MASTER_PROMPT × estado
| Camada | Implementação v0.1 |
|---|---|
| Matemática | `scientific_core/mathematics`, `geometry` |
| Acústica | `scientific_core/acoustics`, `engines/synthesis` |
| Simbólica | `scientific_core/music_theory`, `engines/melody`, `engines/composer` |
| Probabilística | cadeia de Markov funcional em `engines/harmonic` (pesos heurísticos) |
| Neural | não iniciada (Fase 4) |
| Agêntica / Brain | não iniciada (Fase 5) — composer é um pipeline linear |
| Evolutiva | não iniciada (Fase 6) |
| Memória | manifesto JSON por composição; SQLite na Fase 5 |
| Produção | mixagem simples + normalização de pico −1 dBFS |

## Pipeline do compositor v0.1
parâmetros → forma (seções + tensão) → progressão Markov por seção → V7 secundários →
SubV7 contextual (só V7 que resolve por quinta) → motivo A/B + variações → melodia (tempos
fortes ancorados em notas do acorde, saltos ≤ oitava) → cordas com condução parcimoniosa →
baixo (fundamental, quinta, aproximação cromática) → bateria euclidiana (+ 3:2 em tensão ≥ 0,6)
→ GMR validada → crítico → MIDI/WAV/JSON + manifesto.

## v0.3: modulação e reharmonização
Seção B: `tonal_navigation.plan_modulation` → [pivô,] V7(nova) → nova tônica (protegida) → Markov na
nova tonalidade → V7 da tônica principal (retorno). A2: `transformation.plr_reharmonize` antes dos
V7 secundários/SubV7. Regiões tonais registradas em `GMR.key_regions` e usadas pelo crítico.

## v0.4: contramelodia
Após melodia/harmonia/baixo, `_countermelody` amostra a melodia a cada 2 tempos, divide em segmentos
por seção e resolve cada um com `counterpoint.beam_counterpoint` (modo free, abaixo da melodia,
custo menor para notas do acorde, paralelas com o baixo proibidas). Faixa `role="counterpoint"`.
Espécies 2–4 (v0.15–v0.17): `florid.py` é o motor genérico de `per` notas contra uma (2ª: per=2;
3ª: per=4 por compasso, com passagem, bordadura e cambiata); `second.py` é interface sobre ele;
`fourth.py` usa o mesmo `beam_search` com regras/custo plugáveis (síncopas, retardos). A nota da
melodia em cada instante vem de `core/gmr/timeline.sounding_pitch` (v0.17.1); a busca de cada
segmento recebe a última nota emitida (`prev`) e as paralelas com o baixo usam a sonoridade
imediatamente anterior ao ataque. A 5ª espécie (`fifth.py`, v0.18) usa uma grade de colcheias e
uma busca própria sincronizada por posição (ritmo + altura); exige consonância da nota sustentada
em cada tempo. Desde a v0.19 todas as espécies verificam a nota sustentada contra os ataques da
melodia (`timeline.attacks_between` + `species.held_clash`), com degraus de relaxamento no
compositor. O Crítico reverifica com as mesmas regras; um verificador
independente (`tests/scientific/test_counterpoint_independent.py`) não importa os motores.

## v0.20: arranjo
`engines/arrangement` roda no fim do compositor quando `ensemble` é dado. Ele recebe as partes
(melodia, baixo, harmonia, contramelodia) e devolve as faixas. A harmonia vira vozes ou um bloco.
As partes vão aos instrumentos sem inverter o registro (programação dinâmica), com oitavas
escolhidas em conjunto. Melodia e contramelodia andam juntas. A textura acompanha a tensão das
seções. O relatório fica em `constraints["arrangement"]`; o Crítico mede `instrumentation`.

## v0.6: memória
`core/memory/store.py` (SQLite) fica fora do pipeline de geração: `scripts/compose.py` registra a
GMR avaliada; `scripts/memory.py` recebe avaliações humanas e agrega preferências. Nenhum motor lê a
memória ainda (a aprendizagem a partir dela é etapa futura).

## v0.8: camada probabilística aprendida
`core/data/pop909.py` (leitura) → `engines/probabilistic/corpus_tokens.py` (tokens) →
`markov.py` (treino/avaliação, `scripts/train_markov.py`) → JSON em `models/markov/` →
`learned.degree_transitions` → `harmonic.functional_progression(transitions=...)` quando
`harmony_model != "heuristic"`. O compositor só lê o JSON; nunca o corpus.

## v0.9: camada neural
`engines/neural/rhythm_model.py` (PyTorch, opcional) usa os mesmos tokens e split da camada
probabilística; `scripts/train_rhythm.py` treina e compara com Markov. Checkpoints em
`checkpoints/` (fora do Git). Desde a v0.10, `rhythm_model="neural"` faz o compositor importar o
modelo (import tardio; PyTorch só é exigido nesse caso) e amostrar os ritmos dos motivos na CPU.

## v0.11: Genesis Brain
```
pedido (texto | CompositionParams)
  → INTERPRET (nl_parser) → PLAN (Resource Manager + variações determinísticas)
  → GENERATE (composer) ⇄ EVALUATE (critic.metrics + critic.score + preferências da memória)
       ⇄ REPAIR (opcional: transformation.repair no melhor candidato da rodada)
  → SELECT (restrições > satisfação > objetivo+preferência; empate → menor índice)
  → RECORD (memória: composição + experimento) → DONE
```
Limites: candidatos por rodada, rodadas, tempo. A trilha (`trace`) e o ranking vão para o
manifesto (`compose.py --brain`) e para `GMR.constraints["brain"]`.

## v0.13: Genesis Studio
`api/server.py` (`create_app(db_path, out_dir)`) é uma camada fina sobre composer, Brain, Crítico,
síntese e memória; não contém lógica musical. Abrir composição: cache → `.gmr.json` gravado →
regeneração por `params_from_dict` (id e impressão digital conferidos; arquivo com id de
outra composição é ignorado; impressão só sobre os parâmetros gravados no registro). Áudio: MP3 da síntese
própria em `outputs/studio/<id>/`, gerado sob demanda. `studio/` (React + TS + Vite) só fala com a
API; em desenvolvimento o Vite faz proxy de `/api` para `:8765`.

## v0.14: A/B cego
`core/evaluation/blind_ab.py` sorteia pares e a ordem A/B com `random.Random(seed)`; a chave fica só
no servidor (tabela `ab_sessions`, schema 2 da memória) e as peças só são reveladas após o último par.
A preferência é analisada pelo teste do sinal exato; `critic_validation.py --tag ab_blind` usa só
essas avaliações.

## GMR (v0.2.0 adiciona `key_regions`)
`core/gmr/schema.py`: GMR{id, seed, key, scale, tuning, bpm, time_signature, sections[], chords[],
tracks[notes[]], constraints, provenance, metrics}. Tempo em beats; altura MIDI `float`
(preparado para microtonalidade); valida contiguidade de seções e notas dentro da forma.
