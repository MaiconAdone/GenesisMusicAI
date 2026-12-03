"""Laboratorio de contraponto de 1a especie: gera cantus firmus + contrapontos acima e abaixo,
verifica as regras e exporta MIDI (3 faixas) e relatorio JSON.

Uso: .venv\\Scripts\\python.exe scripts\\counterpoint_lab.py --key D --scale minor --length 11 --seed 3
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
    a = ap.parse_args()

    sc = Scale(name_to_pc(a.key), a.scale)
    rng = random.Random(a.seed)
    cf = S.generate_cantus(sc, a.length, rng)
    above = S.strict_counterpoint(cf, sc, rng, above=True)
    below = S.strict_counterpoint(cf, sc, rng, above=False)
    report = {"key": f"{a.key} {a.scale}", "seed": a.seed, "engine": S.ENGINE_VERSION,
              "cantus": [note_name(n) for n in cf], "cantus_violations": len(S.check_cantus(cf, sc))}
    lines = [("Cantus firmus", cf, 0)]
    for label, cp, is_above in (("Contraponto acima", above, True), ("Contraponto abaixo", below, False)):
        if cp is None:
            report[label] = None
            continue
        viol = S.check_pair(cf, cp, sc, is_above, "strict")
        hi, lo = (cp, cf) if is_above else (cf, cp)
        report[label] = {"notes": [note_name(n) for n in cp], "violations": [v.rule for v in viol],
                         "intervals": [S.harmonic_interval(h, w) for h, w in zip(hi, lo)],
                         "motions": [S.motion(hi[i - 1], hi[i], lo[i - 1], lo[i]) for i in range(1, len(cp))]}
        lines.append((label, cp, len(lines)))

    out = ROOT / "outputs" / "counterpoint" / f"{a.key}_{a.scale}_seed{a.seed}".replace("#", "s")
    out.mkdir(parents=True, exist_ok=True)
    mf = mido.MidiFile(ticks_per_beat=480)
    meta = mido.MidiTrack()
    meta.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(a.bpm), time=0))
    mf.tracks.append(meta)
    for name, notes, ch in lines:
        tr = mido.MidiTrack()
        tr.append(mido.MetaMessage("track_name", name=name, time=0))
        tr.append(mido.Message("program_change", program=52 if ch == 0 else 48, channel=ch, time=0))
        for n in notes:  # semibreves (4 tempos)
            tr.append(mido.Message("note_on", note=n, velocity=80, channel=ch, time=0))
            tr.append(mido.Message("note_off", note=n, velocity=0, channel=ch, time=4 * 480))
        mf.tracks.append(tr)
    mf.save(out / "first_species.mid")
    (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=1, ensure_ascii=False))
    ok = all(report.get(k) and not report[k]["violations"] for k in ("Contraponto acima", "Contraponto abaixo"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
