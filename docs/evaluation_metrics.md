# Métricas de avaliação (critic v0.1)

Calculadas em `engines/critic/metrics.py` a partir da GMR. Descrevem propriedades; não são juízo estético.

| Métrica | Definição |
|---|---|
| in_scale_ratio | fração de notas da melodia na escala da tonalidade (cromatismo é permitido) |
| chord_tone_ratio_strong_beats | fração de notas em tempos 1 e 3 que pertencem ao acorde vigente |
| chord_tone_ratio_all | idem, todas as notas |
| pitch_class_entropy_bits | entropia de Shannon das classes de altura da melodia |
| mean_abs_interval / stepwise_ratio | tamanho médio de intervalo; fração de graus conjuntos (≤2 st) |
| leaps_over_octave | saltos > 12 semitons (restrição: 0) |
| motivic_repetition_ratio | fração de trigramas intervalares repetidos |
| chord_symbol_entropy_bits, unique_symbols | diversidade harmônica |
| mean_voice_leading_semitones | distância mínima média entre tríades consecutivas |
| tension_velocity_correlation | Pearson entre tensão planejada e velocidade média por seção |
| constraint_satisfaction | bpm, nº de compassos, tonalidade, acorde final = tônica |
| in_scale_ratio (v0.3) | calculada contra a escala da região tonal vigente (`key_regions`) |
| modulation.established / constraints.modulation_ok | região na tonalidade-alvo contém V7 de modulação seguido da nova tônica |
| plr_substitutions, pivot_chords | contagem de acordes P/L/R e pivôs |
| counterpoint.violations / consonance_ratio | regras de 1ª espécie (modo free) reverificadas contra a melodia soando em cada ataque |
| counterpoint.contrary_motion_ratio | fração de movimentos contrários melodia × contramelodia |
| counterpoint.parallel_perfects_with_bass | 5as/8as paralelas (mesma direção) contramelodia × baixo |
| constraints.counterpoint_ok | 0 violações e todos os segmentos resolvidos |
| midi_roundtrip.valid | nº de notas relidas do .mid = nº de notas da GMR |

Pendentes: similaridade com corpus, avaliação humana, diversidade vs. baseline, métricas acústicas.
