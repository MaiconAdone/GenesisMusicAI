# Roadmap

| Fase | Status |
|---|---|
| 0 — Diagnóstico e infraestrutura | **Parcial**: diagnóstico, venv, caches, Git, scripts. PyTorch CUDA instalado (v0.7.0); FFmpeg dispensado (soundfile) |
| 1 — Scientific Core | **Concluída v0.1** (PCs, intervalos, frequências, escalas, acordes, geometria, simetrias, quintas, trítono, Fourier, Lissajous, euclidianos; testada). Wavelets pendentes |
| 2 — Compositor algorítmico | **Iniciada**: GMR, melodia, harmonia, ritmo, motivos, MIDI, WAV. Contraponto de 1ª–5ª espécies (nota sustentada contra a melodia, v0.19), P/L/R, MusicXML e arranjador (formações, extensões, textura pela tensão, v0.20) feitos |
| 3 — Probabilística | **Baseline v0.8**: Markov aprendido do POP909 (harmonia integrada; melodia avaliada) |
| 4 — Modelos neurais | **Em andamento**: Genesis Rhythm v2 condicionado, integrado ao compositor (opcional) |
| 5 — Genesis Brain | **Iniciada v0.1**: máquina de estados, Crítico/Recursos/Memória como agentes-ferramenta; sem LangGraph |
| 6 — Evolutiva | Não iniciada |
| 7 — Studio | **Iniciada v0.1** (v0.13.0): API local + interface com biblioteca, compor, piano roll, reprodução sincronizada, avaliação e painel; A/B cego na interface (v0.14.0). Faltam edição e waveform |
| 8 — Produção avançada | Não iniciada |
| 9 — Evolução | Não iniciada |

## Próximas tarefas (ordem)
1. ~~Commit inicial do repositório.~~ feito
2. ~~Interpretação de pedido em linguagem natural → `CompositionParams`.~~ feito (v0.2.0, `core/reasoning/nl_parser.py`)
3. ~~Modulação (tonal navigation) e reharmonização por P/L/R.~~ feito (v0.3.0)
4. ~~Contraponto de 1ª espécie e contramelodia.~~ feito (v0.4.0). Pendentes: 2ª–5ª espécies.
5. ~~Exportação MusicXML e MP3/FLAC.~~ feito (v0.5.0) com escritor MusicXML próprio e soundfile (sem music21/FFmpeg).
6. ~~Memória SQLite de composições e avaliações humanas.~~ feito (v0.6.0). Próximo passo natural:
   usar as avaliações para ajustar parâmetros (exige volume mínimo de avaliações reais).
7. ~~Instalar PyTorch CUDA e medir VRAM (Fase 4).~~ feito (v0.7.0): RTX 3060 Laptop 6 GB, ~4,9 GB
   alocáveis.
8. ~~Baseline probabilístico (Fase 3): Markov aprendido de corpus.~~ feito (v0.8.0, POP909).
   Pendente: usar o Markov melódico aprendido no gerador de motivos; corpus além do pop.
9. ~~Primeiro modelo neural pequeno (Genesis Rhythm ~5M) comparado ao baseline.~~ feito (v0.9.0):
   ganho pequeno e significativo sobre Markov 4; 4,8M sobreajusta, 0,43M basta.
10. ~~Ritmo com posição métrica e condicionamento harmônico; uso opcional no gerador de melodia.~~
    feito (v0.10.0). **Pendente do usuário:** ouvir e avaliar os pares de `outputs/ab/rhythm_v2/`.
11. ~~Genesis Brain (Fase 5): orquestração com crítico no laço.~~ feito (v0.11.0, v0.1 determinístico).
12. ~~Ferramenta de validação do Crítico e reparo local.~~ feito (v0.12.0). **Bloqueado por
    dados:** com 6 avaliações o objetivo correlaciona *negativamente* com a nota (ρ = −0,85,
    p = 0,07, insuficiente). Coletar ≥ 20 avaliações cegas antes de mexer nos pesos.
13. ~~Studio (Fase 7): interface local (piano roll, reprodução, avaliação) sobre a GMR.~~ feito
    (v0.13.0, `scripts\studio.ps1`).
14. ~~Studio: sessão de A/B cego na interface (sorteio de ordem por seed, chave oculta até avaliar)
    para destravar o item 12 com ≥ 20 avaliações cegas.~~ feito (v0.14.0). **Pendente do usuário:**
    uma sessão de 10 pares (= 20 avaliações cegas) e depois `critic_validation.py --tag ab_blind`.
15. ~~Contraponto de 2ª espécie (2:1) na contramelodia (Fase 2, pendente desde o item 4).~~ feito
    (v0.15.0).
16. ~~Contraponto de 3ª espécie (4:1, bordaduras e cambiata) na contramelodia.~~ feito (v0.16.0).
17. ~~Contraponto de 4ª espécie (síncopas: preparação, suspensão e resolução descendente) na contramelodia.~~
    feito (v0.17.0). Auditoria e correções da contramelodia/ids/Studio: v0.17.1.
18. ~~Contraponto de 5ª espécie (florido: mistura das espécies 1–4 com colcheias) na contramelodia.~~
    feito (v0.18.0).
19. ~~Espécies 1–4 na contramelodia: nota sustentada consonante enquanto a melodia se move sob ela.~~
    feito (v0.19.0, espécies 1–5): choques de 13–26 % para 1–10 % (ver `docs/project_status.md`).
20. ~~Arranjador: instrumentos com extensão real, formações prontas e textura pela tensão.~~ feito
    (v0.20.0; seletor de formação no Studio na v0.20.1). Próximos passos: articulação/dinâmica
    por instrumento e audição das formações.
