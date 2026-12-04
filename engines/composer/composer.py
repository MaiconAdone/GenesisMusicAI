"""Compositor cientifico-algoritmico (v0.3: modulacao por pivo e reharmonizacao P/L/R).

Pipeline: parametros -> forma/tensao -> progressoes (Markov funcional + V7 secundarios + SubV7
contextual) -> motivo e variacoes -> melodia -> acompanhamento com conducao parcimoniosa ->
baixo -> percussao euclidiana -> GMR validada.
Deterministico por seed (random.Random isolado).
"""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import asdict, dataclass, field
from pathlib import Path

from core.gmr.schema import GMR, ChordEvent, KeyRegion, Note, Provenance, Section, Track, Tuning
from core.gmr.timeline import attacks_between, sounding_pitch
from engines.arrangement.arranger import ENGINE_VERSION as ARRANGER_VERSION
from engines.arrangement.arranger import arrange
from engines.counterpoint import fifth as cpt5
from engines.counterpoint import florid as cpt_florid
from engines.counterpoint import fourth as cpt4
from engines.counterpoint import second as cpt2
from engines.counterpoint import species as cpt
from engines.harmonic import progression as harm
from engines.melody import motif as mel
from engines.probabilistic import learned
from engines.rhythm.rhythm import euclidean, polyrhythm
from engines.tonal_navigation import modulation as nav
from engines.transformation import reharm
from scientific_core.geometry.tonal_geometry import nearest_voicing
from scientific_core.mathematics.pitch import NOTE_NAMES, midi_to_freq, name_to_pc
from scientific_core.music_theory.chords import Chord
from scientific_core.music_theory.scales import Scale

COMPOSER_VERSION = "0.4.0"  # saída padrão (heuristic) inalterada na v0.8.0 do projeto


@dataclass
class SectionSpec:
    name: str
    bars: int
    tension: float


@dataclass
class InstrumentSpec:
    name: str
    program: int  # General MIDI 0..127


@dataclass
class CompositionParams:
    title: str = "Genesis Study"
    key: str = "D"
    scale: str = "minor"
    bpm: float = 96.0
    seed: int = 42
    form: list[SectionSpec] = field(default_factory=lambda: [
        SectionSpec("intro", 4, 0.2), SectionSpec("A", 8, 0.45), SectionSpec("B", 8, 0.8),
        SectionSpec("A2", 8, 0.55), SectionSpec("outro", 4, 0.15),
    ])
    secondary_dominant_prob: float = 0.35
    tritone_sub_prob: float = 0.5
    kick: tuple[int, int] = (3, 8)   # E(k, n) em semicolcheias de meio compasso -> grade 16
    snare: tuple[int, int] = (2, 16)
    hat: tuple[int, int] = (11, 16)
    polyrhythm: tuple[int, int] | None = (3, 2)  # aplicado em secoes de tensao >= 0.6
    instruments: dict[str, InstrumentSpec] = field(default_factory=lambda: {
        "melody": InstrumentSpec("Piano", 0),
        "harmony": InstrumentSpec("Strings", 48),
        "bass": InstrumentSpec("Electric Bass", 33),
    })
    drums: bool = True
    modulation: tuple[str, str] | None = None  # (tonica, escala) alvo, aplicada na secao B
    plr_reharm_prob: float = 0.3  # reharmonizacao P/L/R na reexposicao (A2)
    counterpoint: bool = False  # contramelodia abaixo da melodia
    counterpoint_range: tuple[int, int] = (48, 67)
    # 1: minimas (nota contra nota); 2: seminimas (2 contra 1); 3: seminimas, 4 por compasso (4 contra 1);
    # 4: sincopas (ataque no tempo fraco ligado ao forte; retardos)
    counterpoint_species: int = 1
    harmony_model: str = "heuristic"  # "heuristic" (FUNCTIONAL_MARKOV) | "pop909" (aprendido)
    rhythm_model: str = "cells"  # "cells" (6 celulas fixas) | "neural" (Genesis Rhythm v2)
    rhythm_checkpoint: str = "checkpoints/rhythm/genesis_rhythm_v2_small_cond.pt"
    rhythm_temperature: float = 1.0
    # formacao para o arranjador (chaves de engines.arrangement.instruments.CATALOG); None = faixas fixas
    ensemble: list[str] | None = None


def recorded_params(p: CompositionParams) -> dict:
    """Parametros como gravados na GMR/memoria. `counterpoint_species` == 1 (padrao) e omitido para
    manter iguais os parametros e impressoes digitais de composicoes anteriores a v0.15."""
    params = asdict(p)
    if p.counterpoint_species == 1:
        del params["counterpoint_species"]
    if p.ensemble is None:  # idem para o arranjo (v0.20.0)
        del params["ensemble"]
    return params


def composition_id(params: dict) -> str:
    """Id deterministico sobre TODOS os parametros gravados e a versao do compositor (v0.17.1).

    A formula anterior (`legacy_composition_id`) usava so titulo, seed e modelos: pecas em outra
    tonalidade, andamento, forma, modulacao ou contramelodia recebiam o mesmo id e a memoria
    (upsert por id) trocava silenciosamente uma pela outra."""
    blob = json.dumps(params, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha1(f"{COMPOSER_VERSION}|{blob}".encode()).hexdigest()[:12]


def legacy_composition_id(p: CompositionParams) -> str:
    """Id usado ate a v0.17.0 (registros antigos da memoria continuam com ele)."""
    tag = "" if p.harmony_model == "heuristic" else f"|{p.harmony_model}"
    if p.rhythm_model != "cells":
        tag += f"|rhythm:{p.rhythm_model}"
    if p.counterpoint and p.counterpoint_species != 1:
        tag += f"|cp_species:{p.counterpoint_species}"
    return hashlib.sha1(f"{p.title}|{p.seed}|0.4.0{tag}".encode()).hexdigest()[:12]  # versao de entao


def params_from_dict(d: dict) -> CompositionParams:
    """Inversa de dataclasses.asdict(CompositionParams) (ex.: parâmetros gravados na memória).
    Campos desconhecidos são rejeitados; ausentes assumem o padrão (registros antigos)."""
    known = set(CompositionParams.__dataclass_fields__)
    extra = set(d) - known
    if extra:
        raise ValueError(f"parâmetros desconhecidos: {sorted(extra)}")
    kw = dict(d)
    if "form" in kw:
        kw["form"] = [SectionSpec(**s) for s in kw["form"]]
    if "instruments" in kw:
        kw["instruments"] = {k: InstrumentSpec(**v) for k, v in kw["instruments"].items()}
    for k in ("kick", "snare", "hat", "polyrhythm", "modulation", "counterpoint_range"):
        if kw.get(k) is not None:
            kw[k] = tuple(kw[k])
    return CompositionParams(**kw)


def _neural_cells(p: CompositionParams) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """Ritmos dos dois motivos (1 compasso cada) amostrados na CPU (determinístico por seed).
    PyTorch e o checkpoint só são exigidos quando rhythm_model == "neural"."""
    from engines.neural import rhythm_model as rm  # import tardio: torch é opcional

    path = Path(p.rhythm_checkpoint)
    if not path.is_absolute():
        path = Path(__file__).resolve().parents[2] / path
    if not path.is_file():
        raise FileNotFoundError(f"{path} ausente — rode scripts/train_rhythm.py")
    model, _ = rm.load(path, "cpu")
    bars = rm.sample_bars(model, 8, seed=p.seed + 104729, chord_every=16,
                          temperature=p.rhythm_temperature)
    # um motivo precisa de >= 3 ataques para ser desenvolvido (sequência, inversão, retrógrado)
    usable = [tuple(t / 4 for t in bar) for bar in bars if len(bar) >= MIN_MOTIF_NOTES]
    if len(usable) < 2:
        raise RuntimeError("Genesis Rhythm não gerou 2 compassos com >= 3 notas em 8 tentativas")
    return usable[0], usable[1]


MIN_MOTIF_NOTES = 3


def timbre_for(program: int, role: str) -> str:
    """Timbre aditivo aproximado pela familia General MIDI."""
    if role == "bass" and (32 <= program <= 39 or program in (42, 43)):
        return "bass" if program < 40 else "strings"
    if 0 <= program <= 7:
        return "bell_piano"
    if 40 <= program <= 51:
        return "strings"
    if 32 <= program <= 39:
        return "bass"
    return "additive"


GM_DRUMS = {"kick": 36, "snare": 38, "hat": 42, "rim": 37}


def compose(p: CompositionParams) -> GMR:
    rng = random.Random(p.seed)
    tonic = name_to_pc(p.key)
    scale = Scale(tonic, p.scale)
    bpb = 4.0

    melody_notes: list[Note] = []
    harmony_notes: list[Note] = []
    bass_notes: list[Note] = []
    drum_notes: list[Note] = []
    chord_events: list[ChordEvent] = []
    sections: list[Section] = []

    if p.rhythm_model not in ("cells", "neural"):
        raise ValueError(f"rhythm_model desconhecido: {p.rhythm_model!r}")
    if p.counterpoint_species not in (1, 2, 3, 4, 5):
        raise ValueError(f"counterpoint_species deve ser 1 a 5: {p.counterpoint_species!r}")
    cells = _neural_cells(p) if p.rhythm_model == "neural" else (None, None)
    base_motif = mel.generate_motif(rng, bpb, cells[0])
    secondary_motif = mel.generate_motif(rng, bpb, cells[1])
    voicing = [57, 60, 64, 67]  # vozes iniciais (serao reconduzidas)
    bar = 0

    new_scale = None
    if p.modulation:
        new_scale = Scale(name_to_pc(p.modulation[0]), p.modulation[1])
        if new_scale == scale:
            new_scale = None
    regions: list[KeyRegion] = []
    table = learned.degree_transitions(p.harmony_model, scale)
    new_table = learned.degree_transitions(p.harmony_model, new_scale) if new_scale else None

    for spec in p.form:
        sections.append(Section(name=spec.name, start_bar=bar, bars=spec.bars, tension=spec.tension))
        sec_scale, mod_kind = scale, None
        if spec.name == "B" and new_scale is not None and spec.bars >= 4:
            # modulacao: [pivo,] V7 da nova -> nova tonica ... -> V7 da tonalidade principal (retorno)
            sec_scale = new_scale
            plan, mod_kind = nav.plan_modulation(scale, new_scale)
            body = harm.functional_progression(new_scale, spec.bars - len(plan), rng,
                                               sevenths=spec.tension > 0.3, start=0, cadence=False,
                                               transitions=new_table)
            t = body[0]
            body[0] = Chord(t.root, t.quality, t.function, tags=("new_tonic",))  # protegida
            chords = plan + body
        else:
            chords = harm.functional_progression(scale, spec.bars, rng, sevenths=spec.tension > 0.3,
                                                 start=0 if spec.name != "B" else 5,
                                                 cadence=spec.name != "B", transitions=table)
        if spec.name == "B":  # semicadencia no V; definida ANTES das substituicoes (contexto correto)
            chords[-1] = Chord((tonic + 7) % 12, "7", "V")
        if spec.name == "A2" and p.plr_reharm_prob > 0:  # reexposicao reharmonizada
            chords = reharm.plr_reharmonize(chords, rng, p.plr_reharm_prob)
        chords = harm.add_secondary_dominants(chords, rng, p.secondary_dominant_prob * (0.5 + spec.tension))
        chords = harm.contextual_tritone_subs(chords, rng, p.tritone_sub_prob * spec.tension)
        _add_region(regions, bar, spec.bars, sec_scale, mod_kind)
        theme = secondary_motif if spec.name == "B" else base_motif
        vel_base = int(55 + 50 * spec.tension)

        for i, ch in enumerate(chords):
            t0 = (bar + i) * bpb
            chord_events.append(ChordEvent(start=t0, duration=bpb, root=ch.root, quality=ch.quality,
                                           symbol=ch.symbol, function=ch.function,
                                           pitch_classes=list(ch.pitch_classes), tags=list(ch.tags)))
            # --- harmonia: conducao parcimoniosa de 4 vozes
            pcs = ch.pitch_classes[:4] if len(ch.pitch_classes) >= 4 else ch.pitch_classes
            voicing = nearest_voicing(voicing, pcs, low=52, high=76)
            poly = p.polyrhythm is not None and spec.tension >= 0.6
            if spec.tension < 0.3:
                for n in voicing:
                    harmony_notes.append(_note(n, t0, bpb, vel_base - 15))
            elif poly:  # harmonia em a ataques por meio compasso contra b do baixo (ex.: 3:2)
                a, _ = p.polyrhythm
                for half in (0.0, 2.0):
                    for j in range(a):
                        for n in voicing:
                            harmony_notes.append(_note(n, t0 + half + j * 2.0 / a, 2.0 / a * 0.95,
                                                       vel_base - 12 + (6 if j == 0 else 0)))
            else:
                for beat in (0.0, 1.5, 2.5) if spec.tension >= 0.6 else (0.0, 2.0):
                    d = 1.5 if beat == 0.0 and spec.tension >= 0.6 else (1.0 if spec.tension >= 0.6 else 2.0)
                    for n in voicing:
                        harmony_notes.append(_note(n, t0 + beat, d, vel_base - 12))
            # --- baixo: fundamental + quinta/aproximacao cromatica ao proximo acorde
            root_b = 36 + ((ch.root - 36) % 12)
            nxt = chords[i + 1] if i + 1 < len(chords) else Chord(tonic, "min")
            if spec.tension < 0.3:
                bass_notes.append(_note(root_b, t0, bpb, vel_base))
            else:
                approach = 36 + ((nxt.root - 36) % 12)
                approach += -1 if approach > root_b else 1
                if poly:  # b ataques por meio compasso (b=2 -> seminimas), contra a da harmonia
                    _, b = p.polyrhythm
                    pitches = [root_b, root_b + 7] * b
                    pattern = [(half + j * 2.0 / b, pitches[j], 2.0 / b)
                               for half in (0.0, 2.0) for j in range(b)]
                    pattern[-1] = (pattern[-1][0], approach, pattern[-1][2])
                else:
                    pattern = [(0.0, root_b, 1.5), (1.5, root_b + 7, 0.5),
                               (2.0, root_b, 1.0), (3.0, approach, 1.0)]
                for beat, pitch, d in pattern:
                    bass_notes.append(_note(pitch, t0 + beat, d, vel_base + 5))
            # --- melodia (intro/outro: so a partir da segunda metade)
            if spec.name in ("intro", "outro") and i < spec.bars // 2:
                continue
            kind = "original" if i % 4 == 0 else rng.choice(mel.VARIATIONS)
            mot = mel.vary(theme, kind, rng)
            anchor = rng.choice([0, 2, 4]) + (2 if spec.tension > 0.6 else 0)
            for pitch, st, du, strong in mel.realize(mot, sec_scale, ch, t0, anchor, 72, 62, 86):
                # restricao de conducao: saltos > oitava sao dobrados para dentro da oitava
                if melody_notes:
                    prev = int(melody_notes[-1].pitch)
                    while pitch - prev > 12 and pitch - 12 >= 55:
                        pitch -= 12
                    while prev - pitch > 12 and pitch + 12 <= 91:
                        pitch += 12
                accent = 10 if strong else 0
                melody_notes.append(_note(pitch, st, du * 0.95, min(127, vel_base + accent)))
            # --- percussao euclidiana (16 semicolcheias por compasso)
            if p.drums and spec.name != "intro":
                drum_notes += _drum_bar(p, t0, spec.tension, vel_base)
        bar += spec.bars

    key_name = f"{NOTE_NAMES[tonic]} {p.scale}"
    params = recorded_params(p)
    pid = composition_id(params)
    constraints: dict = {"key": key_name, "bpm": p.bpm, "bars": bar}
    if new_scale is not None:
        constraints["modulation"] = f"{NOTE_NAMES[new_scale.tonic]} {new_scale.name}"
    tracks = []
    for ch_idx, (role, notes, gain) in enumerate((("melody", melody_notes, 0.9),
                                                  ("harmony", harmony_notes, 0.45),
                                                  ("bass", bass_notes, 0.8))):
        inst = p.instruments[role]
        tracks.append(Track(name=inst.name, role=role, program=inst.program, channel=ch_idx,
                            timbre=timbre_for(inst.program, role), gain=gain, notes=notes))
    if p.counterpoint:
        cp_notes, cp_report = _countermelody(p, melody_notes, bass_notes, chord_events, regions, sections)
        inst = p.instruments.get("counterpoint", InstrumentSpec("Viola", 41))
        tracks.append(Track(name=inst.name, role="counterpoint", program=inst.program, channel=3,
                            timbre=timbre_for(inst.program, "counterpoint"), gain=0.6, notes=cp_notes))
        constraints["counterpoint"] = cp_report
    engines = {"harmonic": harm.ENGINE_VERSION, "melody": mel.ENGINE_VERSION,
               "tonal_navigation": nav.ENGINE_VERSION, "transformation": reharm.ENGINE_VERSION}
    if p.ensemble is not None:  # arranjo: as faixas abstratas viram partes dos instrumentos
        parts = {t.role: t.notes for t in tracks}
        tracks, constraints["arrangement"] = arrange(parts, p.ensemble, sections, chord_events)
        engines["arrangement"] = ARRANGER_VERSION
    if p.drums:
        tracks.append(Track(name="Drums", role="drums", program=0, channel=9, is_drum=True,
                            timbre="drums", gain=0.7, notes=drum_notes))
    return GMR(id=pid, title=p.title, seed=p.seed, key_tonic=tonic, key_name=key_name, scale=p.scale,
               tuning=Tuning(), bpm=p.bpm, time_signature=(4, 4), sections=sections,
               key_regions=regions, chords=chord_events, tracks=tracks,
               constraints=constraints,
               provenance=Provenance(generator=f"genesis.composer/{COMPOSER_VERSION}",
                                     engines=engines, parameters=params))


def _countermelody(p: CompositionParams, melody: list[Note], bass: list[Note], chords: list[ChordEvent],
                   regions: list[KeyRegion], sections: list[Section]) -> tuple[list[Note], dict]:
    """Contramelodia abaixo da melodia: 1a especie (uma minima a cada 2 tempos), 2a especie
    (duas seminimas por ponto de 2 tempos; dissonancia fraca so como passagem) ou 3a especie
    (quatro seminimas por compasso; passagem, bordadura e cambiata) ou 4a especie (sincopas: ataque
    no tempo fraco ligado ao forte seguinte; dissonancia so como retardo resolvido por grau abaixo) ou
    5a especie (florido: minimas, seminimas, pares de colcheias e sincopas; final encurtada se a
    melodia ficar dissonante com ela).

    O 'cantus' e a nota da melodia que soa em cada ponto (nas especies 2 e 3, tambem nos tempos
    fracos);
    segmentos contiguos dentro de cada secao sao resolvidos por beam search (modo free) com
    preferencia por notas do acorde vigente.
    RNG proprio (seed + 7919) para nao alterar as demais camadas quando ativado.
    """
    rng = random.Random(p.seed + 7919)
    low, high = p.counterpoint_range
    species = p.counterpoint_species
    per = {1: 1, 2: 2, 3: 4, 4: 2, 5: 8}[species]
    step = 4.0 if species in (3, 5) else 2.0
    out: list[Note] = []
    engine = {1: cpt.ENGINE_VERSION, 2: cpt2.ENGINE_VERSION, 3: cpt_florid.ENGINE_VERSION,
              4: cpt4.ENGINE_VERSION, 5: cpt5.ENGINE_VERSION}[species]
    report = {"segments": 0, "solved": 0, "points": 0, "engine": engine}
    if species != 1:  # chave ausente = 1a especie (mantem identicos os relatorios antigos)
        report["species"] = species

    def sounding(t: float, notes: list[Note] = melody) -> int | None:
        return sounding_pitch(notes, t)

    def chord_pcs(t: float) -> tuple[int, ...]:
        return next((tuple(c.pitch_classes) for c in chords if c.start <= t < c.start + c.duration), ())

    def attacks(t0: float, t1: float, include_start: bool = False) -> list:
        return attacks_between(melody, t0, t1, chord_pcs, include_start)

    def scale_at(t: float) -> Scale:
        r = next(r for r in regions if r.start_bar * 4 <= t < (r.start_bar + r.bars) * 4)
        return Scale(r.tonic, r.scale)

    for s in sections:
        t, end = s.start_bar * 4.0, (s.start_bar + s.bars) * 4.0
        seg: list[tuple[float, int]] = []
        while t < end + 1e-9:
            m = sounding(t) if t < end else None
            if m is not None:
                seg.append((t, m))
            elif seg:
                # segmento colado ao anterior (ex.: fronteira de secao): a 1a nota continua a linha
                prev = None
                if out and abs(out[-1].start + out[-1].duration / 0.95 - seg[0][0]) < 1e-6:
                    prev = (int(out[-1].pitch), None)  # baixo anterior: 1o par da linha do baixo
                if species == 5:
                    out += _solve_segment_fifth(seg, scale_at(seg[0][0]), chord_pcs, rng, low, high,
                                                s.tension, report, sounding, bass, attacks, prev=prev)
                elif per > 1:
                    out += _solve_segment_florid(seg, per, step, scale_at(seg[0][0]), chord_pcs, rng,
                                                 low, high, s.tension, report, sounding, bass, attacks,
                                                 syncopated=species == 4, prev=prev)
                else:
                    bass_line = [(sounding(tt - 0.25, bass), sounding(tt, bass)) for tt, _ in seg]
                    out += _solve_segment(seg, scale_at(seg[0][0]), chord_pcs, rng, low, high,
                                          s.tension, report, bass_line, attacks, prev=prev)
                seg = []
            t += step
    return out, report


def _held_search(run, inner: list) -> tuple[list | None, str | None]:
    """Busca com a regra da nota sustentada (`inner`): 1o inteira; depois sem exigir a final
    sustentada (ela sera encurtada); por ultimo sem a regra (segmento marcado no relatorio)."""
    no_final = inner[:-1] + [[]]
    for inn, soft, label, tries in ((inner, False, "full", ((24, 0), (96, 0))),
                                    (no_final, False, "final_cut", ((24, 0), (96, 0))),
                                    (no_final, True, "soft", ((24, 0), (96, 0), (400, 7))),
                                    (None, False, "unchecked", ((24, 0), (96, 0), (400, 7)))):
        for beam, widen in tries:
            cp = run(beam, widen, inn, soft)
            if cp is not None:
                return cp, label
    return None, None


def _relax(inner: list, lo: int, hi: int, report: dict, attack=None) -> list:
    """Posicoes em que nenhuma altura do ambito evita choque com os ataques da melodia (ex.: varias
    notas fora do acorde por salto num mesmo tempo) ficam sem a regra; contadas em `held_relaxed`."""
    out = []
    for j, ev in enumerate(inner):
        ok = any(not cpt.held_clash(m, ev, above=False) and (attack is None or attack(j, m))
                 for m in range(lo, hi + 1))
        out.append(ev if ok else [])
        report["held_relaxed"] = report.get("held_relaxed", 0) + (not ok)
    return out


def _final_beats(m: int, events: list, full: float) -> float:
    """Duracao da final: ate o primeiro ataque da melodia que choque com ela (ou inteira)."""
    for e in events:
        if cpt.held_clash(m, [e], above=False):
            return e[3]
    return full


def _account(report: dict, label: str, final: float, full: float) -> None:
    report["shortened_finals"] = report.get("shortened_finals", 0) + (final < full - 1e-9)
    report["held_unchecked"] = report.get("held_unchecked", 0) + (label == "unchecked")
    report["held_soft"] = report.get("held_soft", 0) + (label == "soft")


def _solve_segment(seg, scale, chord_pcs, rng, low, high, tension, report, bass_line, attacks,
                   prev=None) -> list[Note]:
    if len(seg) < 2:
        return []
    report["segments"] += 1
    cf = [m for _, m in seg]
    pcs = [chord_pcs(t) for t, _ in seg]
    inner = [attacks(t, t + 2.0) for t, _ in seg]  # a melodia se move enquanto a minima soa
    # alcance: abaixo da nota mais grave da melodia e a no maximo 2 oitavas da mais aguda
    hi_lim = min(high, min(cf) - 3)
    lo_lim = max(low, max(cf) - 24)
    if hi_lim - lo_lim < 7:
        lo_lim = hi_lim - 7
    inner = _relax(inner, lo_lim - 7, hi_lim, report,
                   lambda j, m: cpt.harmonic_interval(cf[j], m) in cpt.CONSONANT)

    def run(beam, widen, inn, soft):
        return cpt.beam_counterpoint(cf, scale, rng, above=False, mode="free", low=lo_lim - widen,
                                     high=hi_lim, chord_pcs=pcs, beam=beam,
                                     avoid_parallels_with=[bass_line], prev=prev, inner=inn,
                                     held_soft=soft)

    cp, label = _held_search(run, inner)
    if cp is None:
        return []
    final = _final_beats(cp[-1], inner[-1], 2.0) if label != "unchecked" else 2.0
    _account(report, label, final, 2.0)
    report["solved"] += 1
    report["points"] += len(cp)
    vel = int(50 + 40 * tension)
    return [_note(m, t, (final if i == len(cp) - 1 else 2.0) * 0.95, vel)
            for i, ((t, _), m) in enumerate(zip(seg, cp))]


def _solve_segment_florid(seg, per, step, scale, chord_pcs, rng, low, high, tension, report, sounding,
                          bass, attacks, syncopated: bool = False, prev=None) -> list[Note]:
    """Especies 2/3/4: `per` posicoes de step/per tempos a partir de cada ponto, exceto o ultimo (que
    dura o ponto inteiro). Na 4a especie (`syncopated`) a nota do tempo forte ligada ao ataque fraco
    anterior vira uma so nota (ligadura)."""
    if len(seg) < 2:
        return []
    report["segments"] += 1
    cf = [m for _, m in seg]
    dt = step / per
    times: list[float] = []
    for t, _ in seg[:-1]:
        times += [t + k * dt for k in range(per)]
    times.append(seg[-1][0])
    # voz dada nos tempos fracos: a nota da melodia que soa ali (se houver pausa, a do tempo forte)
    sub = [[m if (w := sounding(t + k * dt)) is None else w for k in range(1, per)] for t, m in seg[:-1]]
    line = cpt_florid.flatten(cf, per, sub)
    pcs = [chord_pcs(t) for t in times]
    bass_line = [(sounding(t - 0.25, bass), sounding(t, bass)) for t in times]
    inner = [attacks(t, t + dt) for t in times[:-1]] + [attacks(times[-1], times[-1] + step)]
    hi_lim = min(high, min(line) - 3)
    lo_lim = max(low, max(line) - 24)
    if hi_lim - lo_lim < 7:
        lo_lim = hi_lim - 7
    inner = _relax(inner, lo_lim - 7, hi_lim, report)

    def run(beam, widen, inn, soft):
        if syncopated:
            return cpt4.beam_fourth_species(cf, scale, rng, above=False, mode="free", low=lo_lim - widen,
                                            high=hi_lim, cf_weak=[w[0] for w in sub], chord_pcs=pcs,
                                            beam=beam, avoid_parallels_with=[bass_line], prev=prev,
                                            inner=inn, held_soft=soft)
        return cpt_florid.beam_search(cf, scale, rng, per, above=False, mode="free",
                                      low=lo_lim - widen, high=hi_lim, sub=sub, chord_pcs=pcs,
                                      beam=beam, avoid_parallels_with=[bass_line], prev=prev, inner=inn,
                                     held_soft=soft)

    cp, label = _held_search(run, inner)
    if cp is None:
        return []
    final = _final_beats(cp[-1], inner[-1], step) if label != "unchecked" else step
    _account(report, label, final, step)
    report["solved"] += 1
    report["points"] += len(cp)
    vel = int(50 + 40 * tension)
    durs = [dt] * (len(cp) - 1) + [final]
    if syncopated:
        report["suspensions"] = report.get("suspensions", 0) + cpt4.suspensions(
            cf, cp, above=False, cf_weak=[w[0] for w in sub], chord_pcs=pcs)
        notes: list[Note] = []
        for i, (t, m, d) in enumerate(zip(times, cp, durs)):
            if cpt4.is_tied(cp, i, len(cp)):  # ligadura: estende o ataque fraco anterior
                prev = notes[-1]
                notes[-1] = _note(prev.pitch, prev.start, (t - prev.start + d) * 0.95, prev.velocity)
            else:
                notes.append(_note(m, t, d * 0.95, vel - (6 if i % per else 0)))
        return notes
    return [_note(m, t, d * 0.95, vel - (6 if i % per else 0))
            for i, (t, m, d) in enumerate(zip(times, cp, durs))]


def _solve_segment_fifth(seg, scale, chord_pcs, rng, low, high, tension, report, sounding, bass, attacks,
                         prev=None) -> list[Note]:
    """5a especie: grade de colcheias por compasso (cantus = melodia no tempo 1; voz dada em cada
    colcheia = nota da melodia que soa ali); ritmo e alturas escolhidos juntos pela busca."""
    if len(seg) < 2:
        return []
    report["segments"] += 1
    cf = [m for _, m in seg]
    t0 = seg[0][0]
    sub = [[m if (w := sounding(t + k * 0.5)) is None else w for k in range(1, 8)] for t, m in seg[:-1]]
    line = cpt5.flatten(cf, sub)
    times = [t0 + j * 0.5 for j in range(len(line))]
    pcs = [chord_pcs(t) for t in times]
    bass_line = [(sounding(t - 0.25, bass), sounding(t, bass)) for t in times]
    inner = [attacks(t, t + 0.5, True) for t in times[:-1]] + [attacks(times[-1], times[-1] + 4.0)]
    hi_lim = min(high, min(line) - 3)
    lo_lim = max(low, max(line) - 24)
    if hi_lim - lo_lim < 7:
        lo_lim = hi_lim - 7

    def run(beam, widen, inn, soft):
        return cpt5.beam_search(cf, scale, rng, above=False, mode="free", low=lo_lim - widen, high=hi_lim,
                                sub=sub, chord_pcs=pcs, beam=beam, avoid_parallels_with=[bass_line],
                                prev=prev, inner=inn,
                                     held_soft=soft)

    cp, label = _held_search(run, inner)
    if cp is None:
        return []
    final = _final_beats(cp[-1][2], inner[-1], 4.0) if label != "unchecked" else 4.0
    _account(report, label, final, 4.0)
    report["solved"] += 1
    report["points"] += len(cp)
    report["suspensions"] = report.get("suspensions", 0) + cpt5.suspensions(line, cp, False, pcs)
    rhythm = report.setdefault("rhythm", {"halves": 0, "quarters": 0, "eighths": 0, "ties": 0})
    for k, v in cpt5.rhythm_profile(cp).items():
        rhythm[k] += v
    vel = int(50 + 40 * tension)
    last = len(line) - 1
    return [_note(m, t0 + pos * 0.5, (final if pos == last else d * 0.5) * 0.95,
                  vel - (0 if pos % cpt5.PER == 0 else 6)) for pos, d, m in cp]


def _add_region(regions: list[KeyRegion], start: int, bars: int, s: Scale, kind: str | None) -> None:
    """Acrescenta compassos a regiao tonal corrente ou abre uma nova (modulacao/retorno)."""
    if regions and regions[-1].tonic == s.tonic and regions[-1].scale == s.name:
        regions[-1].bars += bars
        return
    if regions and kind is None:
        kind = "return"
    regions.append(KeyRegion(start_bar=start, bars=bars, tonic=s.tonic, scale=s.name,
                             key_name=f"{NOTE_NAMES[s.tonic]} {s.name}", modulation=kind))


def _note(pitch: int, start: float, dur: float, vel: int) -> Note:
    return Note(pitch=pitch, start=round(start, 6), duration=round(dur, 6),
                velocity=max(1, min(127, vel)), frequency=round(midi_to_freq(pitch), 4),
                pitch_class=pitch % 12)


def _drum_bar(p: CompositionParams, t0: float, tension: float, vel: int) -> list[Note]:
    step = 0.25
    out: list[Note] = []
    k8 = euclidean(*p.kick)
    kick = k8 + k8  # meio compasso repetido
    snare = euclidean(*p.snare, rotation=4)  # onsets nos tempos 2 e 4
    hat = euclidean(*p.hat) if tension >= 0.4 else euclidean(4, 16)
    for i in range(16):
        t = t0 + i * step
        if kick[i]:
            out.append(Note(pitch=GM_DRUMS["kick"], start=t, duration=step, velocity=min(127, vel + 10)))
        if snare[i]:
            out.append(Note(pitch=GM_DRUMS["snare"], start=t, duration=step, velocity=min(127, vel + 5)))
        if hat[i]:
            out.append(Note(pitch=GM_DRUMS["hat"], start=t, duration=step,
                            velocity=max(1, vel - 20 + (8 if i % 4 == 0 else 0))))
    if p.polyrhythm and tension >= 0.6:  # rim em 3 contra 2 (grade MMC) sobre cada meio compasso
        grid, pa, _ = polyrhythm(*p.polyrhythm)
        for half in (0.0, 2.0):
            for j, on in enumerate(pa):
                if on:
                    out.append(Note(pitch=GM_DRUMS["rim"], start=t0 + half + j * 2.0 / grid,
                                    duration=0.25, velocity=max(1, vel - 10)))
    return out
