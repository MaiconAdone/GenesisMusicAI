# Changelog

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
