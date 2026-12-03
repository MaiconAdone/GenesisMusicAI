# Protocolo de experimentos

1. Hipótese escrita (o que muda, métrica esperada).
2. Configuração fixa: versão do código, parâmetros, lista de seeds (mín. 20).
3. Execução reprodutível via `scripts/compose.py` ou script em `experiments/<data>_<nome>/`.
4. Coleta: métricas do crítico + recursos (tempo, memória, VRAM quando houver GPU).
5. Comparação com baseline no mesmo conjunto de seeds; reportar média e desvio.
6. Registro em `experiments/<...>/report.md` (e MLflow quando instalado).
7. Avaliação humana quando a hipótese for estética; distinguir descoberta matemática, combinação
   incomum e novidade comprovada.
8. Conclusão + entrada em `decision_log.md` se mudar comportamento padrão.
