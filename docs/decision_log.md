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
| 2026-12-03 | Validação por Spearman + permutação; mínimo de 20 avaliações para agir | notas ordinais 1–5, poucas observações; permutação não supõe normalidade | Pearson, teste t | baixa potência com n pequeno |
| 2026-12-03 | Não ajustar pesos do Crítico com 6 avaliações (ρ = −0,85) | evitar sobreajuste a ruído de uma pessoa e 3 seeds | refitar pesos agora | Crítico pode estar desalinhado até lá |
| 2026-12-03 | Reparo só em tempos fracos, dentro da escala da região, sem contramelodia | preserva âncoras harmônicas e a validade do contraponto | reparar tudo e refazer contraponto | menos alcance |
| 2026-12-03 | Reparo desligado por padrão | ganho marginal (+0,004) e piora média sobre a origem | ligado | — |
| 2026-12-03 | Brain como máquina de estados própria (sem LangGraph) | fluxo linear com um laço; sem LLM; zero dependências; transições testáveis | LangGraph | reavaliar quando houver ramificação real/agentes LLM |
| 2026-12-03 | Agentes = ferramentas sobre estado compartilhado | §12: "não exigir um LLM separado por agente" | um processo/LLM por agente | — |
| 2026-12-03 | Restrições como portão; objetivo = média ponderada de preferências declaradas | violar pedido nunca compensa; pesos configuráveis e documentados | soma única | alvos heurísticos, não validados por ouvintes |
| 2026-12-03 | Sem penalidade por notas fora da escala no objetivo | AGENTS.md regra 9 | penalizar cromatismo | — |
| 2026-12-03 | Preferência humana só com n ≥ 3 por característica, peso 0,2, relativa à média geral | evita decidir por 1 avaliação; não domina o Crítico | média absoluta | lenta para aprender |
| 2026-12-03 | Candidato 0 = seed original com modelos padrão | benchmark compara com a geração única real | todos aleatórios | — |
| 2026-12-03 | Condições do ritmo = posição métrica + distância até a troca de acorde da nota atual | conhecidas antes do próximo ataque no compositor (harmonia vem antes da melodia) | acorde atual, duração | otimismo pelas anotações do POP909 |
| 2026-12-03 | Baseline condicionado (`ContextMarkov`) antes de afirmar ganho neural | o v1 só parecia melhor por ignorar a métrica | comparar só com Markov puro | — |
| 2026-12-03 | small_cond (0,44M) como padrão do `rhythm_model="neural"` | 1,46 vs 1,43 bits do base com 1/11 dos parâmetros; amostragem rápida na CPU | base_cond | — |
| 2026-12-03 | Máscara de barra na amostragem e ≥ 3 notas por motivo | compassos completos; motivos desenvolvíveis | rejeitar a posteriori | menos variedade de motivos longos |
| 2026-12-03 | A/B cego com ordem sorteada por seed e chave separada | evitar viés do avaliador | avaliação aberta | — |
| 2026-12-03 | Ritmo como IOI em semicolcheias (1..16) | ~99% dos IOIs exatos na grade; vocabulário pequeno e comparável ao Markov | duração+pausa, grade 48 | perde tercinas |
| 2026-12-03 | Transformer causal com early stopping na validação | baseline neural padrão; detecta sobreajuste | LSTM/GRU | — |
| 2026-12-03 | Comparar no mesmo conjunto de tokens com bootstrap pareado por frase | evita afirmar melhoria sem evidência | só perplexidade pontual | — |
| 2026-12-03 | Checkpoints fora do Git, carregados com `weights_only=True` | tamanho e segurança (sem pickle arbitrário) | versionar pesos | treino precisa ser refeito em outra máquina |
| 2026-12-03 | POP909 como primeiro corpus (autorizado) | MIT; acordes e tonalidade anotados; melodia separada | Lakh (sem anotação), Nottingham (GPL-3), JSB (sem licença declarada) | viés para pop chinês |
| 2026-12-03 | Split por canção, seed 0, 80/10/10; α na validação | evita vazamento e ajuste no teste | split por segmento | — |
| 2026-12-03 | Raiz cromática / `N` / mudança de tom quebram a sequência de graus | não criar transições que não existem | ignorar o acorde | perde ♭VII em maior |
| 2026-12-03 | Heurístico comparado com mistura ε·uniforme (ε na validação) | heurístico tem zeros; comparação justa | ε fixo | — |
| 2026-12-03 | Modelo salvo em JSON versionado em `models/markov/` | estatística agregada pequena, legível, sem pickle | pickle, recomputar sempre | regenerar ao mudar tokenização |
| 2026-12-03 | `harmony_model` opcional, padrão heurístico; COMPOSER_VERSION mantida | saída padrão e ids antigos preservados | trocar o padrão | impressão digital muda (novo parâmetro) |
| 2026-12-03 | PyTorch 2.11 cu128 (autorizado pelo usuário) | driver 621 suporta CUDA 12.8; índice oficial estável | cu126, CPU-only | ~4 GB no venv |
| 2026-12-03 | PyTorch como dependência opcional `neural` | núcleo simbólico funciona sem GPU; testes de CUDA são pulados | dependência obrigatória | — |
| 2026-12-03 | Precisão padrão de treino futuro: bf16 | 27 TFLOPS medidos vs 7 em fp32 na RTX 3060; mesma faixa dinâmica do fp32 | fp16 + GradScaler | — |
| 2026-12-03 | Memória em SQLite (stdlib), sem ORM | §18 pede SQLite primeiro; zero dependências; auditável | SQLAlchemy, arquivos JSON | migrações manuais (user_version) |
| 2026-12-03 | Sem DELETE na memória | auditabilidade; avaliações são histórico | edição/exclusão | erros de digitação ficam registrados |
| 2026-12-03 | Impressão digital da GMR exclui data, métricas e texto do pedido | detectar regressões: mesma seed/parâmetros/versão ⇒ mesmo hash | hash do JSON completo | — |
| 2026-12-03 | `memory/*.db` fora do Git | dados locais do usuário (avaliações pessoais) | versionar o banco | backup é responsabilidade local |
| 2026-12-03 | Escritor MusicXML próprio em vez de music21 | sem dependências pesadas (matplotlib etc.), controle total, testável por roundtrip | music21 | cobertura menor de recursos de notação |
| 2026-12-03 | FLAC/MP3/OGG via soundfile em vez de FFmpeg | wheel pequeno com libsndfile 1.2.2 (MP3 incluso), já previsto na stack §21; evita binário externo de ~100 MB | FFmpeg | sem controle fino de bitrate MP3 |
| 2026-12-03 | Grafia enarmônica pelo acorde vigente | cifras e notas coerentes (F# em D7, Eb em Eb7) | só armadura | heurística para notas fora do acorde |
| 2026-12-03 | Quantização PCM16 explícita antes de gravar | WAV e FLAC idênticos; reprodutibilidade | conversão interna da libsndfile | — |
| 2026-12-03 | Contraponto por beam search com diversidade (1 estado por par final de notas) | determinístico, rápido; sem diversidade 26% das buscas morriam | DFS/backtracking, CSP | não garante ótimo global |
| 2026-12-03 | Cantus exige saltos compensados e penúltima sem salto > 4ª | cantus "difíceis" tornavam o contraponto impossível | aceitar e falhar | menos variedade |
| 2026-12-03 | Contramelodia em modo free: espaçamento como custo | melodia com âmbito de 2 oitavas tornava regra rígida insolúvel | limite rígido | vozes distantes em picos |
| 2026-12-03 | Contramelodia proíbe 5as/8as paralelas também com o baixo | evita erro clássico entre vozes externas internas | só contra a melodia | menos soluções |
| 2026-12-03 | Modulação na seção B, retorno pelo V7 da tônica | forma ternária A–B–A com contraste tonal; V da tônica funciona como pivô de retorno | modular no fim da peça | B sempre é a região modulante |
| 2026-12-03 | Pivô preferido = ii/IV da nova tonalidade | pré-dominante prepara o V7 → cadência autêntica | qualquer acorde comum | — |
| 2026-12-03 | Sem pivô → modulação direta pelo V7 da nova tonalidade | tonalidades distantes (C→F#) | rota por tonalidades intermediárias | soa abrupta |
| 2026-12-03 | P/L/R só na reexposição (A2), prob. 0,3 | variar sem perder identidade de A | todas as seções | muda saída padrão |
| 2026-12-03 | Parser NL por regras/regex, sem LLM | determinístico, auditável, local; segue §11 (não substituir cálculo por LLM) | LLM local | cobertura limitada de frases |
| 2026-12-03 | Pedidos não suportados são listados, nunca ignorados | honestidade de restrições (§26/§28) | ignorar em silêncio | — |
| 2026-12-03 | Sem bateria quando instrumentos são listados sem percussão | exemplo camerístico do MASTER_PROMPT | sempre bateria | pedido ambíguo |
| 2026-12-03 | Polirritmia a:b na harmonia × baixo (não só na percussão) | 3:2 audível também sem bateria | só rim na bateria | muda saída da v0.1 |
| 2026-12-02 | Saltos melódicos > oitava dobrados para dentro da oitava | restrição de cantabilidade detectada por teste | penalizar no crítico | reduz alcance |
| 2026-12-03 | Studio = FastAPI local + React/TS/Vite; áudio renderizado no servidor (MP3 da síntese própria) e piano roll em canvas | o que se ouve é o mesmo áudio exportado/avaliado; sem segunda síntese no navegador | Tone.js (§21), WaveSurfer, Three.js | sem edição em tempo real; primeiro play renderiza (~s) |
| 2026-12-03 | Studio reabre composições pelo .gmr.json salvo ou regenera por params_from_dict e confere id + impressão digital | memória guarda parâmetros, não a GMR; determinismo permite reconstruir | gravar a GMR no SQLite | reparadas sem arquivo ficam indisponíveis (409) |
| 2026-12-03 | API só em 127.0.0.1, sem autenticação | uso local de uma pessoa | auth/CORS | não expor em rede |
| 2026-12-03 | A/B cego: chave só no servidor (tabela ab_sessions), peças ocultas até o fim, revelação só após o último par | revelar por par enviesaria os pares seguintes; avaliações não cegas já contaminaram o primeiro A/B | revelar por par; chave em arquivo | seed da sessão permite reconstruir a ordem |
| 2026-12-03 | Teste do sinal exato para a preferência A/B | não paramétrico, n pequeno, uma avaliadora | Wilcoxon, Bradley-Terry | baixa potência com < 10 pares |
| 2026-12-03 | 2ª espécie na contramelodia contra a nota real da melodia em cada semínima (tempo fraco incluído) | a melodia do compositor muda dentro da mínima; cantus fixo ignoraria o que soa | manter cantus fixo por mínima | mais restrições por segmento |
| 2026-12-03 | Na 2ª espécie livre, nota fora do acorde no tempo fraco tem tratamento de passagem | coerência com a harmonia (baixo/cordas), não só com a melodia | só dissonância contra a melodia | menos variedade no tempo fraco |
| 2026-12-03 | Cadência estrita em modo menor admite o 6º grau elevado | sem ele não existe 5ª–6ª→8ª acima do 2º grau em menor harmônica (0/30 soluções) | proibir a cadência acima | — |
| 2026-12-03 | `counterpoint_species` omitido dos parâmetros quando 1; GMR_VERSION inalterada | parâmetros/impressões digitais antigos idênticos; o formato da GMR não muda | gravar sempre | campo opcional em parameters |
| 2026-12-03 | Motor genérico `florid` (per notas contra uma) em vez de um módulo por espécie | 2ª e 3ª compartilham linha achatada, busca e quase todas as regras | duplicar a busca | regras por espécie via `per` |
| 2026-12-03 | 3ª espécie na contramelodia = 4 semínimas por compasso (cantus = nota da melodia em cada tempo) | colcheias contra mínimas ficariam densas demais para uma voz de acompanhamento | 4 colcheias por mínima | mesmo andamento rítmico da 2ª; diferença está nas regras e no apoio por compasso |
| 2026-12-04 | 4ª espécie tolera síncopa quebrada (custo alto; estrito ≤ metade) | sem isso 72/480 cantus eram insolúveis (preparação dissonante inevitável); a prática clássica quebra a espécie nesses casos | exigir todas ligadas; gerar outro cantus | taxa de ligadura < 1 (medida e reportada) |
| 2026-12-04 | Cadência frígia: subtônica antes do fim quando o cantus chega à tônica por semitom | Ré# sobre Fá é dissonância de ataque; 0/60 casos frígios resolvíveis | sensível sempre | só na 4ª espécie (1ª–3ª inalteradas) |
| 2026-12-04 | Retardos aceitos: acima 7-6, 4-3, 9-8; abaixo só 2-3 (9-10) | tipos clássicos; 7-8 abaixo e retardo de trítono são proibidos | aceitar 4-5 abaixo | menos variedade abaixo |
| 2026-12-03 | GMR 0.2.0: campo `key_regions` (registro retroativo, feito na v0.3) | crítico precisa saber a tonalidade de cada trecho modulante | inferir a tonalidade das notas | GMR 0.1.0 sem o campo continua válida |
| 2026-12-04 | Nota que soa = início mais recente ≤ t ainda soando (`core/gmr/timeline`) | a primeira nota que cobre t devolvia a anterior (folga do legato) em 68 % dos ataques | primeira nota que cobre t | saída da contramelodia muda |
| 2026-12-04 | Paralelas com o baixo pela sonoridade imediatamente anterior ao ataque | o baixo muda no meio de notas longas/ligadas; comparar ataques escondia 5as/8as | só nos ataques | menos soluções |
| 2026-12-04 | Continuidade entre segmentos da contramelodia (salto e paralela com a última nota emitida) | fronteiras de seção tinham trítonos e 7as | segmentos independentes | primeira nota do segmento mais restrita |
| 2026-12-04 | Id = sha1(versão + todos os parâmetros gravados); id antigo aceito como legado | id por título+seed colidia entre tonalidades/andamentos e a memória substituía registros | manter e acrescentar sufixo | ids novos mudam para as mesmas entradas |
| 2026-12-04 | Impressão digital conferida só sobre os parâmetros gravados no registro | parâmetros novos com padrão entram em `provenance.parameters` e quebravam registros antigos | gravar a GMR inteira | — |
| 2026-12-04 | COMPOSER_VERSION mantida; motores de contraponto 0.2.0 | sem contraponto a saída é idêntica; a versão do motor já vai para a proveniência | subir a versão do compositor | regenerar contramelodia antiga dá outra saída (verificada como divergente) |
| 2026-12-04 | `compose.py` acrescenta o id ao slug quando a pasta já é de outra composição | slug por pedido+tonalidade+seed sobrescreveu arquivos | slug sempre com id | nomes mais longos só em colisão |
| 2026-12-04 | 5ª espécie em grade de colcheias com busca sincronizada por posição | ritmo e alturas dependem um do outro; comparar estados no mesmo instante evita favorecer notas longas | escolher o ritmo por compasso e depois as alturas | ~0,2 s por contraponto |
| 2026-12-04 | Gramática rítmica fixa (mínima/semínima, par de colcheias no 2º/4º tempo, síncopa do tempo 3) | cobre a prática da espécie florida e mantém a busca pequena | ritmos livres | sem colcheia isolada nem semínima pontuada |
| 2026-12-04 | Nota sustentada consonante em cada tempo em que soa (5ª espécie) | a melodia real se move sob notas longas | só ataques (como nas espécies 1–4) | menos soluções; final às vezes encurtada |
| 2026-12-04 | Final do segmento encurtada em vez de dissonante | mantém a regra acima sem deixar segmento sem solução (28 de 40 composições tinham segmento sem solução) | aceitar a dissonância; deixar o segmento vazio | pausa antes do próximo segmento |
| 2026-12-04 | Nota sustentada aceita dissonância tratada pela própria melodia (passagem/bordadura) e entre notas do acorde | a dissonância é responsabilidade da voz que se move; 4ª entre vozes superiores e 7ª do acorde são consonâncias do conjunto | exigir consonância simples (v0.18 na 5ª) | aceita choques sem resolução explícita entre notas do acorde |
| 2026-12-04 | Regra da nota sustentada em degraus: rígida → final encurtada → custo alto (20) → sem regra | regra rígida deixava 25–53 % dos segmentos sem solução | descartar o segmento | `held_soft` frequente na 1ª/2ª espécie (medido e reportado) |
| 2026-12-04 | Posição sem nenhuma altura possível fica sem a regra (`held_relaxed`) | melodia com várias notas fora do acorde por salto num tempo; nenhuma nota sustentada evita o choque | cair o segmento inteiro para o modo brando | choques residuais concentrados nessas posições |
| 2026-12-04 | `held_clashes` informativo no Crítico (não entra em `violations`) | o compositor relaxa a regra onde ela é impossível; contar como violação reprovaria peças sem alternativa | violação | métrica precisa ser lida junto com o relatório do compositor |
| 2026-12-04 | Extensões dos instrumentos de orchestralibrary.com (escrita → real pela transposição) | tabela única com transposições explícitas; a página da Wikipedia só traz as extensões numa imagem | inventar "regiões confortáveis" | só a extensão e o centro dela; uma fonte só |
| 2026-12-04 | Atribuição linha → instrumento por programação dinâmica que preserva a ordem de registro | o algoritmo húngaro pôs o violoncelo na voz aguda e a viola no baixo | húngaro / guloso | formação precisa listar instrumentos de registros distintos |
| 2026-12-04 | Deslocamentos de oitava escolhidos em conjunto, com penalidade por cruzamento entre linhas vizinhas | deslocamentos independentes puseram o violino 2 acima do violino 1 | deslocamento por linha | busca por produto cartesiano (até ~10 linhas × 3 candidatos) |
| 2026-12-04 | Com contramelodia, melodia e contramelodia recebem o mesmo deslocamento, escolhido para não precisar dobrar nenhuma nota das duas | dobrar notas da melodia (cantus firmus) criou 5ª/8ª diretas e cruzamentos (8/30 no quinteto de metais) | dobrar nota a nota com verificação local; dobrar frases inteiras (pior: 9/10) | a contramelodia pode ir a outro instrumento mais grave |
| 2026-12-04 | Textura pela tensão: dobra da melodia (≥ 0,6) e afinamento das vozes internas (< 0,3) | instrumentação deve acompanhar a forma (MASTER_PROMPT: crítico avalia instrumentação) | textura fixa | limiares escolhidos à mão, não calibrados por audição |
| 2026-12-04 | Formato da GMR inalterado (sem bump de GMR_VERSION) | o arranjo só preenche faixas e `constraints["arrangement"]`, campos que já existiam | campo novo na GMR | relatório do arranjo é dicionário livre |
