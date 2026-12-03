# Arquitetura

Dependências fluem em um único sentido (sem ciclos):

```
scientific_core  (matemática, teoria, geometria, acústica — puro, sem estado)
      ↑
engines          (rhythm, harmonic, melody, critic, synthesis, composer)
      ↑
core/gmr         (schema compartilhado; importado por composer/critic/synthesis)
      ↑
scripts / (futuro) core/brain, api, studio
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

## GMR v0.1.0
`core/gmr/schema.py`: GMR{id, seed, key, scale, tuning, bpm, time_signature, sections[], chords[],
tracks[notes[]], constraints, provenance, metrics}. Tempo em beats; altura MIDI `float`
(preparado para microtonalidade); valida contiguidade de seções e notas dentro da forma.
