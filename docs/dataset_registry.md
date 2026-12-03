# Registro de datasets

## Em uso

### POP909 (baixado 2026-12-03, autorizado pelo usuário)
- Origem: https://github.com/music-x-lab/POP909-Dataset (`POP909.zip`, 21,9 MB).
- Licença: **MIT** (LICENSE do repositório: "Copyright (c) 2020 Music X Lab"). A licença cobre o
  dataset (arranjos MIDI e anotações); as canções originais têm autores próprios → usamos apenas
  estatísticas agregadas (transições), sem reproduzir trechos.
- SHA-256 do zip: `32CEDCC22585EFF9C090791941A0C4E5E6372DAA2A11F7B04BD038F941AC32C6`.
- Local: `datasets/raw/pop909/` (fora do Git). 909 canções, 7.445 arquivos.
- Split: por canção, `split_ids(seed=0)` → treino 727, validação 91, teste 91.
- Usos: `models/markov/pop909_harmony_v1.json` (treino+validação).

Outros dados: composições sintéticas geradas pelo próprio sistema (`outputs/compositions/*`).

## Candidatos verificados (não baixados)
| Dataset | Licença (fonte oficial, 2026-12-03) | Observação |
|---|---|---|
| Lakh MIDI | CC-BY 4.0 | 176.581 MIDIs; sem acordes anotados; qualidade irregular |
| Nottingham (jukedeck) | GPL-3.0 | ABC/MIDI com acordes; copyleft |
| JSB Chorales (czhuang) | não declarada | não usar sem esclarecer |
| MAESTRO, GiantMIDI-Piano | a verificar | — |

Regra: domínio público da obra ≠ domínio público da gravação/transcrição. Registrar origem, licença,
hash e split antes de qualquer uso; separar obras relacionadas antes do aumento de dados.
