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
regeneração por `params_from_dict` (id e impressão digital conferidos). Áudio: MP3 da síntese
própria em `outputs/studio/<id>/`, gerado sob demanda. `studio/` (React + TS + Vite) só fala com a
API; em desenvolvimento o Vite faz proxy de `/api` para `:8765`.

## GMR (v0.2.0 adiciona `key_regions`)
`core/gmr/schema.py`: GMR{id, seed, key, scale, tuning, bpm, time_signature, sections[], chords[],
tracks[notes[]], constraints, provenance, metrics}. Tempo em beats; altura MIDI `float`
(preparado para microtonalidade); valida contiguidade de seções e notas dentro da forma.
