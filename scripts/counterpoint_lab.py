"""Laboratorio de contraponto (1a a 5a especie): gera cantus firmus + contrapontos acima e abaixo,
verifica as regras e exporta MIDI (3 faixas) e relatorio JSON.

Uso: .venv\\Scripts\\python.exe scripts\\counterpoint_lab.py --key D --scale minor --length 11 --seed 3 [--species 2|3|4|5]
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

import mido

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engines.counterpoint import fifth as V
from engines.counterpoint import florid as F
from engines.counterpoint import fourth as Q
from engines.counterpoint import species as S
from scientific_core.mathematics.pitch import name_to_pc, note_name
from scientific_core.music_theory.scales import Scale


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", default="D")
    ap.add_argument("--scale", default="minor")
    ap.add_argument("--length", type=int, default=11)
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--bpm", type=float, default=72)
    ap.add_argument("--species", type=int, choices=(1, 2, 3, 4, 5), default=1)
    a = ap.parse_args()

    sc = Scale(name_to_pc(a.key), a.scale)
    rng = random.Random(a.seed)
    cf = S.generate_cantus(sc, a.length, rng)
    per = {1: 1, 2: 2, 3: 4, 4: 2, 5: 8}[a.species]
    if a.species == 5:
        above = V.strict_fifth_species(cf, sc, rng, above=True)
        below = V.strict_fifth_species(cf, sc, rng, above=False)
    elif a.species == 4:
        above = Q.strict_fourth_species(cf, sc, rng, above=True)
        below = Q.strict_fourth_species(cf, sc, rng, above=False)
    elif per == 1:
        above = S.strict_counterpoint(cf, sc, rng, above=True)
        below = S.strict_counterpoint(cf, sc, rng, above=False)
    else:
        above = F.strict(cf, sc, rng, per, above=True)
        below = F.strict(cf, sc, rng, per, above=False)
    report = {"key": f"{a.key} {a.scale}", "seed": a.seed, "species": a.species,
              "engine": {1: S.ENGINE_VERSION, 4: Q.ENGINE_VERSION, 5: V.ENGINE_VERSION}.get(a.species, F.ENGINE_VERSION),
              "cantus": [note_name(n) for n in cf], "cantus_violations": len(S.check_cantus(cf, sc))}
    lines = [("Cantus firmus", cf, 0)]
    for label, cp, is_above in (("Contraponto acima", above, True), ("Contraponto abaixo", below, False)):
        if cp is None:
            report[label] = None
            continue
        if a.species == 5:  # notas (posicao, duracao) em colcheias
            viol = V.check(cf, cp, sc, is_above, "strict")
            grid = V.flatten(cf)
            ivs = [S.harmonic_interval(*((m, grid[p]) if is_above else (grid[p], m))) for p, _, m in cp]
            report[label] = {"notes": [f"{note_name(m)}:{d / 2:g}{'~' if V.is_tie((p, d, m)) else ''}"
                                       for p, d, m in cp],
                             "violations": [v.rule for v in viol], "intervals": ivs,
                             "rhythm": V.rhythm_profile(cp),
                             "suspensions": V.suspensions(grid, cp, is_above)}
            lines.append((label, cp, len(lines)))
            continue
        if a.species == 1:
            viol = S.check_pair(cf, cp, sc, is_above, "strict")
        else:
            viol = (Q.check(cf, cp, sc, is_above, "strict") if a.species == 4
                    else F.check(cf, cp, sc, per, is_above, "strict"))
        base = cf if per == 1 else F.flatten(cf, per)
        hi, lo = (cp, base) if is_above else (base, cp)
        report[label] = {"notes": [note_name(n) for n in cp], "violations": [v.rule for v in viol],
                         "intervals": [S.harmonic_interval(h, w) for h, w in zip(hi, lo)],
                         "motions": [S.motion(hi[i - 1], hi[i], lo[i - 1], lo[i]) for i in range(1, len(cp))]}
        lines.append((label, cp, len(lines)))

    out = ROOT / "outputs" / "counterpoint" / f"{a.key}_{a.scale}_seed{a.seed}".replace("#", "s")
    beats = 4 // per  # 2a: minimas; 3a: seminimas contra a semibreve do cantus
    out.mkdir(parents=True, exist_ok=True)
    mf = mido.MidiFile(ticks_per_beat=480)
    meta = mido.MidiTrack()
    meta.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(a.bpm), time=0))
    mf.tracks.append(meta)
    for name, notes, ch in lines:
        tr = mido.MidiTrack()
        tr.append(mido.MetaMessage("track_name", name=name, time=0))
        tr.append(mido.Message("program_change", program=52 if ch == 0 else 48, channel=ch, time=0))
        events: list[list[int]] = []  # [nota, tempos]; cantus em semibreves, ultima nota semibreve
        for k, n in enumerate(notes):
            if ch and a.species == 5:  # (posicao, duracao em colcheias, altura); final = semibreve
                events.append([n[2], 4 if k == len(notes) - 1 else n[1] / 2])
                continue
            dur = 4 if (ch == 0 or k == len(notes) - 1) else beats
            if ch and a.species == 4 and Q.is_tied(notes, k, len(notes)):
                events[-1][1] += dur  # ligadura: prolonga o ataque do tempo fraco
            else:
                events.append([n, dur])
        for n, dur in events:
            tr.append(mido.Message("note_on", note=n, velocity=80, channel=ch, time=0))
            tr.append(mido.Message("note_off", note=n, velocity=0, channel=ch, time=round(dur * 480)))
        mf.tracks.append(tr)
    mf.save(out / (["first", "second", "third", "fourth", "fifth"][a.species - 1] + "_species.mid"))
    (out / f"report_species{a.species}.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=1, ensure_ascii=False))
    ok = all(report.get(k) and not report[k]["violations"] for k in ("Contraponto acima", "Contraponto abaixo"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
