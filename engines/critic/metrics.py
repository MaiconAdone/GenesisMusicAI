"""Critico multicriterio v0.1: metricas objetivas calculadas da GMR.

Metricas descrevem propriedades; nao sao juizo estetico. Dissonancia/cromatismo nao penalizam.
"""

from __future__ import annotations

import itertools
import math
from collections import Counter

from core.gmr.schema import GMR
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
        "modulation": modulation,
        "form": {"sections": per_section, "tension_velocity_correlation": corr},
        "constraints": constraints,
        "constraint_satisfaction": round(sum(constraints.values()) / len(constraints), 4),
    }


def _counterpoint_metrics(g: GMR, mel) -> dict | None:
    """Reverifica a contramelodia contra a melodia que soa em cada ataque (regras de 1a especie, modo
    free) e mede movimento contrario e paralelas perfeitas com o baixo (informativo)."""
    track = next((t for t in g.tracks if t.role == "counterpoint"), None)
    if track is None:
        return None

    def sounding(notes, t):
        return next((int(n.pitch) for n in notes if n.start <= t + 1e-9 < n.start + n.duration + 0.06), None)

    bass = next((t.notes for t in g.tracks if t.role == "bass"), [])
    scale = Scale(g.key_tonic, g.scale)
    cps = sorted(track.notes, key=lambda n: n.start)
    segs: list[list] = []
    for n in cps:
        starts = {s.start_bar * g.beats_per_bar for s in g.sections}
        if segs and abs(n.start - segs[-1][-1].start - 2.0) < 1e-6 and n.start not in starts:
            segs[-1].append(n)
        else:
            segs.append([n])
    violations, consonant, total, contrary, moves, bass_par = 0, 0, 0, 0, 0, 0
    for seg in segs:
        cp = [int(n.pitch) for n in seg]
        cf = [sounding(mel, n.start) for n in seg]
        if any(x is None for x in cf):
            violations += 1
            continue
        violations += len(cpt.check_pair(cf, cp, scale, above=False, mode="free"))
        for i in range(len(cp)):
            total += 1
            consonant += cpt.harmonic_interval(cf[i], cp[i]) in cpt.CONSONANT
            if i:
                mv = cpt.motion(cf[i - 1], cf[i], cp[i - 1], cp[i])
                moves += 1
                contrary += mv == "contrary"
                b0, b1 = sounding(bass, seg[i - 1].start), sounding(bass, seg[i].start)
                if b0 is not None and b1 is not None:
                    iv0, iv1 = (cp[i - 1] - b0) % 12, (cp[i] - b1) % 12
                    if iv0 == iv1 and iv1 in cpt.PERFECT and (cp[i] - cp[i - 1]) * (b1 - b0) > 0:
                        bass_par += 1
    rep = g.constraints.get("counterpoint", {})
    return {"notes": len(cps), "segments": len(segs), "violations": violations,
            "consonance_ratio": round(consonant / max(1, total), 4),
            "contrary_motion_ratio": round(contrary / max(1, moves), 4),
            "parallel_perfects_with_bass": bass_par,
            "all_segments_solved": rep.get("segments", 0) == rep.get("solved", 0)}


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
