# Otimização de hardware (RTX 3060 Laptop 6 GB, Ryzen 7 5800H, 31 GB RAM)

## Medido (v0.1, CPU apenas)
- Composição de 32 compassos: ~0,07 s.
- Renderização WAV 82 s @44,1 kHz: 4–11 s (síntese aditiva NumPy, laço por nota).
- Pico de alocação Python: ~153 MB (dominado pelo buffer de áudio float64 por faixa).

## Oportunidades
- Renderização: cache de notas idênticas (pitch, duração, timbre) e float32 → menos tempo e memória.
- GPU: não usada; só adotar para DSP quando benefício for medido.

## Fase 4 (planejado, não validado)
FP16/AMP, gradient accumulation/checkpointing, batch dinâmico, early stopping; monitorar VRAM
alocada/reservada via `torch.cuda.max_memory_allocated`. Validar cada configuração antes de adotar.
