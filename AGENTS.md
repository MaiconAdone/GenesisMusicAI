# Instruções permanentes para agentes de programação

1. `MASTER_PROMPT.md` é a especificação. Este projeto é independente (não usar ambientes/bancos de Synapse ou outros).
2. Tudo em `D:\GenesisMusicAI`: venv `.venv` (Python 3.12), caches em `.cache/`. Nunca instalar globalmente.
3. Antes de concluir qualquer tarefa: `.venv\Scripts\python.exe -m pytest -q` e `.venv\Scripts\python.exe -m ruff check .` sem erros.
4. Nada é "implementado" sem teste e evidência. Não inventar métricas, referências nem resultados.
5. Cálculos musicais são determinísticos; nunca substituí-los por LLM. Aleatoriedade só via `random.Random(seed)` isolado.
6. Toda mudança de formato da GMR incrementa `GMR_VERSION` e atualiza `docs/decision_log.md`.
7. Pedir autorização para: downloads grandes (PyTorch, datasets, modelos), mudanças globais, ações destrutivas.
8. Verificar licença de cada dataset/modelo antes do uso (`docs/dataset_registry.md`, `docs/model_registry.md`).
9. Dissonância e cromatismo não são erros automáticos no crítico.
10. Atualizar `CHANGELOG.md`, `docs/project_status.md` e `ROADMAP.md` ao final de cada entrega.
11. Criar módulos apenas quando houver implementação real (sem arquivos vazios simulando progresso).
