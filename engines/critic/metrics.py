"""Critico multicriterio v0.1: metricas objetivas calculadas da GMR.

Metricas descrevem propriedades; nao sao juizo estetico. Dissonancia/cromatismo nao penalizam.
"""

from __future__ import annotations

import itertools
import math
from collections import Counter

from core.gmr.schema import GMR
from core.gmr.timeline import attacks_between, sounding_pitch
from engines.arrangement.instruments import by_program
from engines.counterpoint import fifth as cpt5
from engines.counterpoint import florid as cpt_florid
from engines.counterpoint import fourth as cpt4
from engines.counterpoint import species as cpt
from scientific_core.geometry.tonal_geometry import voice_leading_distance
from scientific_core.music_theory.scales import Scale

ENGINE_VERSION = "0.1.0"


def entropy(counts: Counter) -> float:
    total = sum(counts.values())
    return -sum(c / total * math.log2(c / total) for c in counts.values() if c) if total else 0.0


def evaluate(g: GMR) -> dict:
    scale = Scale(g.key_tonic, g.scale)
    mel = sorted((n for t in g.tracks if t.role == "melody" for n in t.notes), key=lambda n: n.start)
    pitches = [int(n.pitch) for n in mel]
    intervals = [b - a for a, b in itertools.pairwise(pitches)]

    def chord_at(t: float):
        for c in g.chords:
            if c.start <= t < c.start + c.duration:
                return c
        return None

    strong = [n for n in mel if abs(n.start % 2.0) < 1e-9]
    ct_strong = sum(1 for n in strong if (c := chord_at(n.start)) and int(n.pitch) % 12 in c.pitch_classes)
    bpb = g.beats_per_bar

    def scale_at(t: float) -> Scale:
        """Escala da regiao tonal vigente (modulacao); tonalidade principal se nao houver regioes."""
        for r in g.key_regions:
            if r.start_bar * bpb <= t < (r.start_bar + r.bars) * bpb:
                return Scale(r.tonic, r.scale)
        return scale

    in_scale = sum(1 for n in mel if scale_at(n.start).contains(int(n.pitch)))
    chord_tones_any = sum(1 for n in mel if (c := chord_at(n.start)) and int(n.pitch) % 12 in c.pitch_classes)

    # repeticao: proporcao de trigramas intervalares repetidos (reuso motivico)
    tri = Counter(tuple(intervals[i:i + 3]) for i in range(len(intervals) - 2))
    repeated = sum(c for c in tri.values() if c > 1)

    vl = []
    for a, b in zip(g.chords, g.chords[1:]):
        pa, pb = a.pitch_classes[:3], b.pitch_classes[:3]
        vl.append(voice_leading_distance(pa, pb))

    syms = [c.symbol for c in g.chords]
    tags = Counter(tag for c in g.chords for tag in c.tags)
    per_section = {}
    for s in g.sections:
        b0, b1 = s.start_bar * g.beats_per_bar, (s.start_bar + s.bars) * g.beats_per_bar
        notes = [n for t in g.tracks for n in t.notes if b0 <= n.start < b1]
        per_section[s.name] = {
            "tension_target": s.tension,
            "note_density_per_bar": round(len(notes) / s.bars, 2),
            "mean_velocity": round(sum(n.velocity for n in notes) / max(1, len(notes)), 1),
        }
    tens = [s.tension for s in g.sections]
    vels = [per_section[s.name]["mean_velocity"] for s in g.sections]
    corr = _pearson(tens, vels)

    total_bars = sum(s.bars for s in g.sections)
    constraints = {
        "bpm_ok": g.constraints.get("bpm") == g.bpm,
        "bars_ok": g.constraints.get("bars") == total_bars,
        "key_ok": g.constraints.get("key") == g.key_name,
        "final_chord_is_tonic": bool(g.chords) and g.chords[-1].root == g.key_tonic,
    }
    counterpoint = _counterpoint_metrics(g, mel)
    if counterpoint is not None:
        constraints["counterpoint_ok"] = counterpoint["violations"] == 0 and counterpoint["all_segments_solved"]
    instrumentation = _instrumentation(g)
    if "arrangement" in g.constraints:
        constraints["instrument_ranges_ok"] = instrumentation["out_of_range"] == 0
    modulation = None
    if "modulation" in g.constraints:
        modulation = _modulation_evidence(g)
        constraints["modulation_ok"] = modulation["established"]
    return {
        "critic_version": ENGINE_VERSION,
        "melody": {
            "notes": len(mel),
            "range_semitones": (max(pitches) - min(pitches)) if pitches else 0,
            "in_scale_ratio": round(in_scale / max(1, len(pitches)), 4),
            "chord_tone_ratio_strong_beats": round(ct_strong / max(1, len(strong)), 4),
            "chord_tone_ratio_all": round(chord_tones_any / max(1, len(mel)), 4),
            "pitch_class_entropy_bits": round(entropy(Counter(p % 12 for p in pitches)), 4),
            "mean_abs_interval": round(sum(map(abs, intervals)) / max(1, len(intervals)), 3),
            "stepwise_ratio": round(sum(1 for i in intervals if abs(i) <= 2) / max(1, len(intervals)), 4),
            "leaps_over_octave": sum(1 for i in intervals if abs(i) > 12),
            "motivic_repetition_ratio": round(repeated / max(1, sum(tri.values())), 4),
        },
        "harmony": {
            "chords": len(g.chords),
            "unique_symbols": len(set(syms)),
            "chord_symbol_entropy_bits": round(entropy(Counter(syms)), 4),
            "mean_voice_leading_semitones": round(sum(vl) / max(1, len(vl)), 3),
            "secondary_dominants": tags.get("secondary_dominant", 0),
            "tritone_substitutions": tags.get("tritone_sub", 0),
            "plr_substitutions": tags.get("plr", 0),
            "pivot_chords": tags.get("pivot", 0),
        },
        "tonal_regions": [r.key_name for r in g.key_regions],
        "counterpoint": counterpoint,
        "instrumentation": instrumentation,
        "modulation": modulation,
        "form": {"sections": per_section, "tension_velocity_correlation": corr},
        "constraints": constraints,
        "constraint_satisfaction": round(sum(constraints.values()) / len(constraints), 4),
    }


def _counterpoint_metrics(g: GMR, mel) -> dict | None:
    """Reverifica a contramelodia contra a melodia que soa em cada posicao (regras da 1a a 5a especie,
    modo free) e mede movimento contrario e paralelas perfeitas com o baixo (informativo).
    `consonance_ratio` e `contrary_motion_ratio` consideram os tempos fortes (na 4a especie, os
    ataques: o tempo forte ligado pode ser um retardo dissonante)."""
    track = next((t for t in g.tracks if t.role == "counterpoint"), None)
    if track is None:
        return None

    def sounding(notes, t):
        return sounding_pitch(notes, t)

    def chord_at(t):
        return next((tuple(c.pitch_classes) for c in g.chords if c.start <= t < c.start + c.duration), ())

    rep = g.constraints.get("counterpoint", {})
    species = rep.get("species", 1)
    per = {1: 1, 2: 2, 3: 4, 4: 2, 5: 8}[species]
    spacing = (4.0 if species in (3, 5) else 2.0) / per
    bass = next((t.notes for t in g.tracks if t.role == "bass"), [])
    scale = Scale(g.key_tonic, g.scale)
    cps = sorted(track.notes, key=lambda n: n.start)
    starts = {s.start_bar * g.beats_per_bar for s in g.sections}
    segs: list[list] = []
    for n in cps:
        # 4a especie: notas ligadas duram 2 posicoes; o proximo ataque vem ao fim da nota nominal
        gap = round(segs[-1][-1].duration / 0.95) * spacing if (segs and species == 4) else spacing
        if segs and species == 5:  # 5a especie: proxima nota comeca no fim nominal da anterior
            gap = segs[-1][-1].duration / 0.95
        if segs and abs(n.start - segs[-1][-1].start - gap) < 1e-6 and n.start not in starts:
            segs[-1].append(n)
        else:
            segs.append([n])
    violations, consonant, total, contrary, moves, bass_par = 0, 0, 0, 0, 0, 0
    kinds = {"passing": 0, "neighbor": 0, "cambiata": 0}
    n_susp, n_tied, n_slots = 0, 0, 0
    for a, b in itertools.pairwise(segs):  # segmentos colados (fronteira de secao): a linha continua
        last, first = a[-1], b[0]
        if abs(last.start + last.duration / 0.95 - first.start) < 1e-6:
            pre = (sounding(bass, first.start - 0.25), sounding(bass, first.start))
            violations += not cpt.continues_from((int(last.pitch), None), int(first.pitch), [[pre]])
    rhythm = {"halves": 0, "quarters": 0, "eighths": 0, "ties": 0}
    for seg in segs:
        if species == 5:  # grade de colcheias; regras e ritmo verificados por `fifth.check`
            s0 = seg[0].start
            notes5 = [(round((n.start - s0) / 0.5), round(n.duration / 0.95 / 0.5), int(n.pitch))
                      for n in seg]
            last = notes5[-1][0]
            cf = [sounding(mel, s0 + 4.0 * i) for i in range(last // cpt5.PER + 1)]
            if last % cpt5.PER or len(cf) < 2 or any(x is None for x in cf):
                violations += 1
                continue
            sub = [[m if (w := sounding(mel, s0 + 4.0 * i + 0.5 * k)) is None else w for k in range(1, 8)]
                   for i, m in enumerate(cf[:-1])]
            grid = cpt5.flatten(cf, sub)
            pcs = [chord_at(s0 + 0.5 * j) for j in range(len(grid))]
            # regra da nota sustentada medida a parte (`held_clashes`): aqui so as demais regras
            violations += len(cpt5.check(cf, notes5, scale, above=False, mode="free", sub=sub,
                                         chord_pcs=pcs, inner=[[] for _ in grid]))
            n_susp += cpt5.suspensions(grid, notes5, False, pcs)
            for k, v in cpt5.rhythm_profile(notes5).items():
                rhythm[k] += v
            times = [n.start for n in seg]
            cp = [int(n.pitch) for n in seg]
            line = [grid[pos] for pos, _, _ in notes5]
            strong = [i for i, (pos, _, _) in enumerate(notes5) if pos % cpt5.PER == 0]
            for i in range(1, len(cp) - 1):
                if notes5[i][0] % cpt5.PER and cpt.harmonic_interval(line[i], cp[i]) not in cpt.CONSONANT:
                    d0, d1 = cp[i] - cp[i - 1], cp[i + 1] - cp[i]
                    kinds["passing" if d0 * d1 > 0 else "neighbor"] += 1
        elif species == 4:  # grade de posicoes (uma por tempo) com a nota que soa em cada uma
            t_end = seg[-1].start
            times = [seg[0].start + k * spacing for k in range(round((t_end - seg[0].start) / spacing) + 1)]
            cp = [next(int(n.pitch) for n in reversed(seg) if n.start <= t + 1e-9) for t in times]
        else:
            times = [n.start for n in seg]
            cp = [int(n.pitch) for n in seg]
        if species != 5:
            line = [sounding(mel, t) for t in times]
            if per > 1:  # tempo fraco sobre pausa da melodia: vale a nota do tempo forte
                line = [line[j - j % per] if (j % per and line[j] is None) else line[j]
                        for j in range(len(line))]
            if any(x is None for x in line) or (per > 1 and len(cp) % per != 1):
                violations += 1
                continue
            strong = list(range(0, len(cp), per))
            if species == 4:  # consonancia/movimento medidos nos ataques (o forte ligado pode ser retardo)
                strong = [j for j in range(len(cp)) if not cpt4.is_tied(cp, j, len(cp))]
                pcs = [chord_at(t) for t in times]
                violations += len(cpt4.check(line[0::2], cp, scale, above=False, mode="free",
                                             cf_weak=line[1::2], chord_pcs=pcs))
                n_susp += cpt4.suspensions(line[0::2], cp, above=False, cf_weak=line[1::2], chord_pcs=pcs)
                n_tied += sum(cpt4.is_tied(cp, j, len(cp)) for j in range(2, len(cp) - 1, 2))
                n_slots += max(0, (len(cp) - 1) // 2 - 1)
            elif per > 1:
                pcs = [chord_at(t) for t in times]
                cf = line[0::per]
                sub = [line[i * per + 1:(i + 1) * per] for i in range(len(cf) - 1)]
                violations += len(cpt_florid.check(cf, cp, scale, per, above=False, mode="free", sub=sub,
                                                   chord_pcs=pcs))
                for j in range(1, len(cp) - 1):
                    if j % per and cpt.harmonic_interval(line[j], cp[j]) not in cpt.CONSONANT:
                        d0, d1 = cp[j] - cp[j - 1], cp[j + 1] - cp[j]
                        kinds["passing" if d0 * d1 > 0 and abs(d1) <= 2 else
                              "neighbor" if abs(d1) <= 2 else "cambiata"] += 1
            else:
                violations += len(cpt.check_pair(line, cp, scale, above=False, mode="free"))
        for k, i in enumerate(strong):
            total += 1
            consonant += cpt.harmonic_interval(line[i], cp[i]) in cpt.CONSONANT
            if k:
                h = strong[k - 1]
                moves += 1
                contrary += cpt.motion(line[h], line[i], cp[h], cp[i]) == "contrary"
        for i in range(1, len(cp)):
            # sonoridade logo antes do ataque (cp[i-1] ainda soa) -> sonoridade do ataque
            b0, b1 = sounding(bass, max(times[i - 1], times[i] - 0.25)), sounding(bass, times[i])
            if b0 is not None and b1 is not None:
                iv0, iv1 = (cp[i - 1] - b0) % 12, (cp[i] - b1) % 12
                if iv0 == iv1 and iv1 in cpt.PERFECT and (cp[i] - cp[i - 1]) * (b1 - b0) > 0:
                    bass_par += 1
    held_clashes, held_points = _held_clashes(cps, mel, species, chord_at)
    out = {"notes": len(cps), "segments": len(segs), "violations": violations,
           "held_clashes": held_clashes, "held_points": held_points,
            "consonance_ratio": round(consonant / max(1, total), 4),
            "contrary_motion_ratio": round(contrary / max(1, moves), 4),
            "parallel_perfects_with_bass": bass_par,
            "all_segments_solved": rep.get("segments", 0) == rep.get("solved", 0)}
    if species != 1:  # campos extras so na 2a especie (metricas da 1a ficam identicas)
        out.update(species=species, passing_tones=kinds["passing"])
        if species == 3:
            out["weak_dissonances"] = kinds
        if species == 4:
            del out["passing_tones"]
            out.update(suspensions=n_susp, tie_ratio=round(n_tied / max(1, n_slots), 4))
        if species == 5:
            out.update(weak_dissonances={"passing": kinds["passing"], "neighbor": kinds["neighbor"]},
                       suspensions=n_susp, rhythm=rhythm)
    return out


def _instrumentation(g: GMR) -> dict:
    """Notas fora da extensao de cada instrumento do catalogo (pelo programa GM; instrumentos fora do
    catalogo ficam com `out_of_range` = None) e densidade da textura por secao (faixas com notas)
    contra a tensao alvo."""
    tracks, total = [], 0
    bpb = g.beats_per_bar
    for t in g.tracks:
        if t.is_drum:
            continue
        inst = by_program(t.program)
        oor = None if inst is None else sum(not inst.low <= n.pitch <= inst.high for n in t.notes)
        total += oor or 0
        tracks.append({"name": t.name, "role": t.role, "notes": len(t.notes), "out_of_range": oor})
    active = {}
    for s in g.sections:
        b0, b1 = s.start_bar * bpb, (s.start_bar + s.bars) * bpb
        active[s.name] = sum(any(b0 <= n.start < b1 for n in t.notes) for t in g.tracks if not t.is_drum)
    corr = _pearson([s.tension for s in g.sections], [float(active[s.name]) for s in g.sections])
    return {"tracks": tracks, "out_of_range": total, "active_tracks_by_section": active,
            "density_tension_correlation": corr}


def _held_clashes(cps, mel, species: int, chord_at) -> tuple[int, int]:
    """Ataques da melodia sob notas sustentadas da contramelodia e quantos chocam com ela
    (`species.held_clash`: aceita consonancia, passagem/bordadura da melodia e dissonancia entre
    notas do acorde; na 4a/5a especie, o retardo depois do tempo forte). Informativo: onde nenhuma
    altura evita o choque o compositor relaxa a regra (relatorio `held_relaxed`/`held_soft`)."""
    strong = 4.0 if species == 5 else 2.0
    susp = cpt4.SUSPENSIONS_BELOW
    clashes = points = 0
    for n in cps:
        end = n.start + n.duration / 0.95
        for ev in attacks_between(mel, n.start, end, chord_at):
            points += 1
            t = n.start + ev[3]
            crossed = species in (4, 5) and int(n.start / strong + 1e-9) < int(t / strong + 1e-9)
            clashes += cpt.held_clash(int(n.pitch), [ev], above=False, allow=susp if crossed else ())
    return clashes, points


def _modulation_evidence(g: GMR) -> dict:
    """Modulacao estabelecida = existe regiao na tonalidade-alvo e, nela, um V7 de modulacao
    seguido da nova tonica (cadencia autentica na nova tonalidade)."""
    target = g.constraints["modulation"]
    bpb = g.beats_per_bar
    region = next((r for r in g.key_regions if r.key_name == target), None)
    if region is None:
        return {"target": target, "established": False, "reason": "regiao ausente"}
    r0, r1 = region.start_bar * bpb, (region.start_bar + region.bars) * bpb
    chords = [c for c in g.chords if r0 <= c.start < r1]
    cadence = any("modulation_dominant" in a.tags and b.root == region.tonic and
                  (a.root - b.root) % 12 == 7 for a, b in itertools.pairwise(chords))
    pivot = next((c.symbol + " (" + c.function + ")" for c in chords if "pivot" in c.tags), None)
    return {"target": target, "type": region.modulation, "start_bar": region.start_bar,
            "bars": region.bars, "pivot": pivot, "authentic_cadence_in_new_key": cadence,
            "established": cadence}


def _pearson(x: list[float], y: list[float]) -> float | None:
    n = len(x)
    if n < 2:
        return None
    mx, my = sum(x) / n, sum(y) / n
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    if sx == 0 or sy == 0:
        return None
    return round(sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy), 4)
