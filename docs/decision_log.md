# Registro de decisões

| Data | Decisão | Justificativa | Alternativas | Riscos |
|---|---|---|---|---|
| 2026-12-02 | Python 3.12.10 em vez de 3.11 | 3.11 não instalado; 3.12 suportado por NumPy/SciPy/PyTorch | instalar 3.11 | baixo |
| 2026-12-02 | Sem PyTorch/FFmpeg nesta etapa | não necessários para Fases 0–2; download grande requer autorização | instalar já | adiamento da Fase 4 |
| 2026-12-02 | Síntese WAV própria em NumPy (sem FluidSynth) | zero dependências binárias, determinístico, didático | FluidSynth + SoundFont | timbre simples |
| 2026-12-02 | GMR em Pydantic v2, tempo em beats, altura float | validação forte; preparada para microtonalidade | dataclasses, music21 | migração de schema |
| 2026-12-02 | Pipeline linear no composer (sem LangGraph) | escopo v0.1; LangGraph só quando houver ramificação/agentes | LangGraph | refatoração na Fase 5 |
| 2026-12-02 | V7 secundário e SubV7 aplicados de trás para frente | garante que o alvo de cada substituição já seja definitivo (bug corrigido) | passada única para frente | — |
| 2026-12-02 | Semicadência do B fixada antes das substituições | evitava SubV7 resolvendo em acorde substituído (D#7→A7) | — | — |
| 2026-12-03 | Parser NL por regras/regex, sem LLM | determinístico, auditável, local; segue §11 (não substituir cálculo por LLM) | LLM local | cobertura limitada de frases |
| 2026-12-03 | Pedidos não suportados são listados, nunca ignorados | honestidade de restrições (§26/§28) | ignorar em silêncio | — |
| 2026-12-03 | Sem bateria quando instrumentos são listados sem percussão | exemplo camerístico do MASTER_PROMPT | sempre bateria | pedido ambíguo |
| 2026-12-03 | Polirritmia a:b na harmonia × baixo (não só na percussão) | 3:2 audível também sem bateria | só rim na bateria | muda saída da v0.1 |
| 2026-12-02 | Saltos melódicos > oitava dobrados para dentro da oitava | restrição de cantabilidade detectada por teste | penalizar no crítico | reduz alcance |
