# Modelos matemáticos implementados (v0.1)

| Conceito | Fórmula / algoritmo | Código | Teste |
|---|---|---|---|
| Frequência MIDI | f(n)=440·2^((n−69)/12) e inversa | `pitch.midi_to_freq/freq_to_midi` | ida-volta 0..127, A4/C4/A5 |
| N-EDO | f=f0·2^(n/N) | `pitch.edo_freq`, `scales.edo_scale` | 24-EDO |
| Cents | 1200·log2(f2/f1) | `pitch.cents` | oitava = 1200 |
| Classe de altura | n mod 12 | `pitch.pc` | |
| Tₖ, Iₐ, Q, SubV7 | (n+k), (2a−n), (n+7), (r+6) mod 12 | `pitch.*` | 12 quintas = ciclo completo |
| Forma normal / prima | rotação mais compacta (Rahn); min(normal, inversão) zerada | `normal_form`, `prime_form` | maior/menor → (0,3,7); V7 → (0,2,5,8) |
| Vetor intervalar | contagem de ic1..ic6 | `interval_vector` | tríade maior <001110>, cromática <12×5,6> |
| Simetrias | {k: Tₖ(S)=S}, {k: TₖI(S)=S} | `transpositional_symmetries` etc. | aumentada {0,4,8}, dim7 {0,3,6,9} |
| Aproximação EDO | passo = round(N·log2(r)), erro em cents | `best_edo_approximation` | quinta: 12-EDO −1,955 c; 53-EDO < 0,1 c |
| Campo harmônico | empilhamento de terças sobre graus | `diatonic_chord` | Dó maior com tétrades |
| P, L, R | transformações neo-riemannianas | `tonal_geometry.P/L/R` | involuções; LR(C)=G |
| Tonnetz | (x,y) mínimos com 7x+4y ≡ p (mod 12) | `tonnetz_coords` | todas as 12 PCs |
| Condução de vozes | min Σ distância circular sobre permutações (L1) | `voice_leading_distance`, `nearest_voicing` | C→F parcimonioso |
| Síntese aditiva | s(t)=Σ Aₖ sin(2πfₖt+φₖ), descarta > Nyquist | `signals.additive` | FFT recupera 440 Hz (±0,5 Hz) |
| Pico espectral | FFT Hann + interpolação parabólica log | `dominant_frequency` | |
| Lissajous | x=A sin(at+δ), y=B sin(bt) | `signals.lissajous` | |
| Euclidiano E(k,n) | onset em i ⇔ (i·k mod n) < k | `rhythm.euclidean` | IOIs de tresillo, cinquillo, E(7,16) |
| Polirritmia a:b | grade = MMC(a,b) | `rhythm.polyrhythm` | 3:2 → grade 6 |
| Progressão | cadeia de Markov de 1ª ordem sobre graus, pesos heurísticos (T→S→D→T) | `harmonic.FUNCTIONAL_MARKOV` | determinismo por seed |
| Distância tonal | |S₁∩S₂| notas comuns; distância no ciclo de quintas entre relativas maiores | `modulation.key_distance` | Dm/F: 7 e 0; C/F#: 2 e 6 |
| Acorde-pivô | interseção dos campos harmônicos (tríades), ordenada pela função na nova tonalidade | `pivot_chords` | Dm→F: Gm (iv=ii) |
| Reharmonização | substituição por P/L/R (1 voz move ≤ 2 st) | `reharm.plr_reharmonize` | parcimônia verificada |
| Movimento | contrário/oblíquo/direto/paralelo pelo sinal de Δ de cada voz | `species.motion` | |
| Contraponto 1ª espécie | consonâncias {0,3,4,7,8,9} mod 12; proibidas paralelas/diretas perfeitas; cláusula 7→8 | `species.check_pair` | exemplos e 640 casos |
| Beam search | custo = salto + tipo de movimento + perfeitas internas + repetição + salto não compensado + nota fora do acorde + espaçamento; feixe B com 1 estado por (n₋₁, n) | `species.beam_counterpoint` | determinismo por seed |
| Entropia | H=−Σ p log2 p | `critic.entropy` | |

**Atenção:** `FUNCTIONAL_MARKOV` é heurístico; desde a v0.8.0 há alternativa aprendida (`harmony_model="pop909"`): Markov de ordem k por contagem com suavização de Lidstone, P(x|ctx)=(c(ctx,x)+α)/(c(ctx)+α|V|), α escolhido na validação; avaliação por entropia cruzada (bits/token) e perplexidade 2^H no teste (`engines/probabilistic/markov.py`). Validade matemática ≠ qualidade estética.
