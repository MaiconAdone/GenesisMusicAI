"""Exportacao GMR -> MusicXML 4.0 (partwise), sem dependencias externas.

- Quantizacao em grade de 1/12 de tempo (divisions=12): cobre semicolcheias e tercinas.
- Cada faixa vira uma parte; notas com o mesmo ataque viram acorde; sobreposicoes sao truncadas
  (projecao monofonica de acordes); pequenas lacunas de legato (<= 2/12 tempo) sao absorvidas.
- Duracoes decompostas em figuras notaveis (pontuadas e tercinas) com ligaduras de valor,
  divididas nas barras de compasso.
- Grafia enarmonica pela armadura da tonalidade (regioes tonais geram mudanca de armadura).
"""

from __future__ import annotations

import itertools
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from core.gmr.schema import GMR, Track

ENGINE_VERSION = "0.1.0"
DIV = 12  # divisoes por seminima

# (divisoes, tipo, pontuada, tercina) em ordem decrescente para decomposicao gulosa
FIGURES: list[tuple[int, str, bool, bool]] = [
    (48, "whole", False, False), (36, "half", True, False), (24, "half", False, False),
    (18, "quarter", True, False), (12, "quarter", False, False), (9, "eighth", True, False),
    (8, "quarter", False, True), (6, "eighth", False, False), (4, "eighth", False, True),
    (3, "16th", False, False), (2, "16th", False, True), (1, "32nd", False, True),
]

_LETTERS = "CDEFGAB"
_NATURAL = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_SHARP_ORDER = "FCGDAEB"
_FLAT_ORDER = "BEADGCF"
_C_MAJOR_CHROMATIC = {1: ("C", 1), 3: ("E", -1), 6: ("F", 1), 8: ("A", -1), 10: ("B", -1)}
_MODE_OFFSET = {"major": 0, "ionian": 0, "minor": 3, "aeolian": 3, "harmonic_minor": 3,
                "melodic_minor": 3, "dorian": 10, "phrygian": 8, "lydian": 7, "mixolydian": 5,
                "locrian": 1}
# armaduras canonicas: tonica maior (pc) -> numero de quintas
_FIFTHS = {0: 0, 7: 1, 2: 2, 9: 3, 4: 4, 11: 5, 6: 6, 1: -5, 8: -4, 3: -3, 10: -2, 5: -1}
_DRUM_DISPLAY = {36: ("F", 4), 38: ("C", 5), 37: ("C", 5), 42: ("G", 5)}


def key_fifths(tonic: int, scale: str) -> int:
    """Quintas da armadura (relativa maior para modos/menores)."""
    return _FIFTHS[(tonic + _MODE_OFFSET.get(scale, 0)) % 12]


@dataclass
class Speller:
    fifths: int
    minor_leading_tones: set[int] = field(default_factory=set)

    def key_alter(self, letter: str) -> int:
        if self.fifths > 0 and letter in _SHARP_ORDER[: self.fifths]:
            return 1
        if self.fifths < 0 and letter in _FLAT_ORDER[: -self.fifths]:
            return -1
        return 0

    def _cands(self, pc: int) -> list[tuple[str, int]]:
        return [(L, (pc - _NATURAL[L] + 6) % 12 - 6) for L in _LETTERS
                if abs((pc - _NATURAL[L] + 6) % 12 - 6) <= 1]

    def _diatonic(self, pc: int) -> tuple[str, int] | None:
        return next((c for c in self._cands(pc) if c[1] == self.key_alter(c[0])), None)

    def spell_pc(self, pc: int) -> tuple[str, int]:
        """Grafia sem contexto de acorde."""
        cands = self._cands(pc)
        d = self._diatonic(pc)
        if d:
            return d
        if pc in self.minor_leading_tones:  # sensivel da menor: sempre elevada
            return max(cands, key=lambda c: c[1] - self.key_alter(c[0]))
        if self.fifths == 0 and pc in _C_MAJOR_CHROMATIC:
            return _C_MAJOR_CHROMATIC[pc]
        # cromatismo ascendente (resolve em nota diatonica um semitom acima) -> elevado
        if self._diatonic((pc + 1) % 12):
            raised = [c for c in cands if c[1] == self.key_alter(c[0]) + 1]
            if raised:
                return raised[0]
        pref = 1 if self.fifths > 0 else -1
        return min(cands, key=lambda c: (abs(c[1]), -c[1] * pref))

    def spell_root(self, pc: int, quality: str = "") -> tuple[str, int]:
        """Fundamental de acorde: diatonica se possivel; acordes diminutos cromaticos sao sensiveis
        (elevados, ex.: C#dim7); demais cromaticos -> menor alteracao, bemol no empate
        (bII, bVI, bVII, subV)."""
        d = self._diatonic(pc)
        if d:
            return d
        if quality in ("dim", "dim7", "m7b5") and self._diatonic((pc + 1) % 12):
            raised = [c for c in self._cands(pc) if c[1] == self.key_alter(c[0]) + 1]
            if raised:
                return raised[0]
        return min(self._cands(pc), key=lambda c: (abs(c[1]), c[1]))

    def spell(self, midi: int, chord=None) -> tuple[str, int, int]:
        """-> (letra, alteracao, oitava). `chord`: ChordEvent vigente (grafia por tercas sobrepostas)."""
        pc = midi % 12
        letter_alt = None
        if chord is not None and pc in chord.pitch_classes:
            k = list(chord.pitch_classes).index(pc)
            offset = {"sus2": (0, 1, 4), "sus4": (0, 3, 4)}.get(chord.quality, ())
            off = offset[k] if k < len(offset) else (2 * k) % 7
            rl, _ = self.spell_root(chord.root, chord.quality)
            letter = _LETTERS[(_LETTERS.index(rl) + off) % 7]
            alt = (pc - _NATURAL[letter] + 6) % 12 - 6
            if abs(alt) <= 2:
                letter_alt = (letter, alt)
        letter, alt = letter_alt or self.spell_pc(pc)
        octave = (midi - alt) // 12 - 1
        return letter, alt, octave


def speller_for(tonic: int, scale: str) -> Speller:
    f = key_fifths(tonic, scale)
    major_tonic = (tonic + _MODE_OFFSET.get(scale, 0)) % 12
    # sensivel da relativa menor (ex.: C# em Re menor / Fa maior) e da propria tonica
    return Speller(f, {(major_tonic + 8) % 12, (tonic + 11) % 12})


def spelled_progression(g: GMR) -> list[str]:
    """Cifras com grafia enarmonica pela tonalidade da regiao (ex.: Eb7 em vez de D#7)."""
    from scientific_core.mathematics.pitch import NOTE_NAMES

    regions = sorted((r.start_bar, r.tonic, r.scale) for r in g.key_regions) or [(0, g.key_tonic, g.scale)]
    out = []
    for c in g.chords:
        bar = int(c.start // g.beats_per_bar)
        _, tonic, scale = [r for r in regions if r[0] <= bar][-1]
        letter, alt = speller_for(tonic, scale).spell_root(c.root, c.quality)
        acc = {-2: "bb", -1: "b", 0: "", 1: "#", 2: "##"}[alt]
        out.append(letter + acc + c.symbol[len(NOTE_NAMES[c.root]):])
    return out


# ------------------------------------------------------------------ eventos

@dataclass
class Event:
    start: int  # divisoes
    end: int
    pitches: list[int]  # vazio = pausa
    velocity: int = 80


def track_events(t: Track, total: int) -> list[Event]:
    """Projeta a faixa em eventos nao sobrepostos (acordes) quantizados, com pausas."""
    groups: dict[int, Event] = {}
    for n in t.notes:
        s = round(n.start * DIV)
        e = max(s + 1, round((n.start + n.duration) * DIV))
        if s >= total:
            continue
        g = groups.setdefault(s, Event(s, e, [], n.velocity))
        g.end = max(g.end, e)
        p = round(n.pitch)
        if p not in g.pitches:
            g.pitches.append(p)
    evs = sorted(groups.values(), key=lambda x: x.start)
    for a, b in itertools.pairwise(evs):
        if a.end > b.start:
            a.end = b.start
        elif b.start - a.end <= 2 and not t.is_drum:
            a.end = b.start  # absorve lacuna de legato
    if evs:
        evs[-1].end = min(evs[-1].end, total)
    out: list[Event] = []
    cursor = 0
    for e in evs:
        if e.start > cursor:
            out.append(Event(cursor, e.start, []))
        e.pitches.sort()
        out.append(e)
        cursor = e.end
    if cursor < total:
        out.append(Event(cursor, total, []))
    return out


def decompose(d: int) -> list[tuple[int, str, bool, bool]]:
    out = []
    while d > 0:
        f = next(f for f in FIGURES if f[0] <= d)
        out.append(f)
        d -= f[0]
    return out


# ------------------------------------------------------------------ escrita

def _sub(parent: ET.Element, tag: str, text: str | int | None = None, **attrs) -> ET.Element:
    el = ET.SubElement(parent, tag, {k.replace("_", "-"): str(v) for k, v in attrs.items()})
    if text is not None:
        el.text = str(text)
    return el


def _clef(t: Track) -> tuple[str, int]:
    if t.is_drum:
        return "percussion", 2
    pitches = [n.pitch for n in t.notes] or [60]
    return ("F", 4) if sum(pitches) / len(pitches) < 57 else ("G", 2)


def to_musicxml(g: GMR, path: str | Path | None = None) -> ET.ElementTree:
    bar = int(g.beats_per_bar * DIV)
    n_bars = sum(s.bars for s in g.sections)
    total = n_bars * bar
    regions = {r.start_bar: (r.tonic, r.scale) for r in g.key_regions} or {0: (g.key_tonic, g.scale)}
    section_marks = {s.start_bar: s.name for s in g.sections}

    def chord_at(div: int):
        beat = div / DIV
        return next((c for c in g.chords if c.start <= beat < c.start + c.duration), None)

    root = ET.Element("score-partwise", version="4.0")
    work = _sub(root, "work")
    _sub(work, "work-title", g.title)
    ident = _sub(root, "identification")
    enc = _sub(ident, "encoding")
    _sub(enc, "software", f"Genesis Music AI notation/{ENGINE_VERSION}")
    _sub(_sub(ident, "miscellaneous"), "miscellaneous-field", g.id, name="gmr-id")
    plist = _sub(root, "part-list")
    for i, t in enumerate(g.tracks, start=1):
        sp = _sub(plist, "score-part", id=f"P{i}")
        _sub(sp, "part-name", t.name)
        si = _sub(sp, "score-instrument", id=f"P{i}-I1")
        _sub(si, "instrument-name", t.name)
        mi = _sub(sp, "midi-instrument", id=f"P{i}-I1")
        _sub(mi, "midi-channel", t.channel + 1)
        if not t.is_drum:
            _sub(mi, "midi-program", t.program + 1)

    for i, t in enumerate(g.tracks, start=1):
        part = _sub(root, "part", id=f"P{i}")
        events = track_events(t, total)
        clef_sign, clef_line = _clef(t)
        speller = None
        ei = 0
        pending: list[Event] = list(events)
        for m in range(n_bars):
            meas = _sub(part, "measure", number=m + 1)
            m0, m1 = m * bar, (m + 1) * bar
            if m in regions or m == 0:
                speller = speller_for(*(regions.get(m) or regions[min(regions)]))
                attrs = _sub(meas, "attributes")
                if m == 0:
                    _sub(attrs, "divisions", DIV)
                key = _sub(attrs, "key")
                _sub(key, "fifths", speller.fifths)
                if m == 0:
                    num, den = g.time_signature
                    tm = _sub(attrs, "time")
                    _sub(tm, "beats", num)
                    _sub(tm, "beat-type", den)
                    clef = _sub(attrs, "clef")
                    _sub(clef, "sign", clef_sign)
                    _sub(clef, "line", clef_line)
            if i == 1 and m == 0:
                d = _sub(meas, "direction", placement="above")
                met = _sub(_sub(d, "direction-type"), "metronome")
                _sub(met, "beat-unit", "quarter")
                _sub(met, "per-minute", round(g.bpm, 2))
                _sub(d, "sound", tempo=round(g.bpm, 2))
            if i == 1 and m in section_marks:
                d = _sub(meas, "direction", placement="above")
                _sub(_sub(d, "direction-type"), "rehearsal", section_marks[m])
            # eventos que intersectam o compasso
            while ei < len(pending) and pending[ei].start < m1:
                ev = pending[ei]
                s, e = max(ev.start, m0), min(ev.end, m1)
                pieces = decompose(e - s)
                chord = chord_at(ev.start)
                for k, fig in enumerate(pieces):
                    tie_start = (k < len(pieces) - 1) or (e < ev.end)
                    tie_stop = (k > 0) or (s > ev.start)
                    _write_note(meas, ev, fig, speller, t, tie_start, tie_stop, chord)
                if ev.end <= m1:
                    ei += 1
                else:
                    break
        assert ei == len(pending), "eventos nao consumidos"

    tree = ET.ElementTree(root)
    ET.indent(tree, space=" ")
    if path is not None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(b'<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n')
            fh.write(b'<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN" '
                     b'"http://www.musicxml.org/dtds/partwise.dtd">\n')
            tree.write(fh, encoding="utf-8", xml_declaration=False)
    return tree


def _write_note(meas, ev: Event, fig, speller: Speller, t: Track, tie_start: bool, tie_stop: bool,
                chord=None):
    dur, ftype, dotted, triplet = fig
    pitches = ev.pitches or [None]
    for j, p in enumerate(pitches):
        note = _sub(meas, "note")
        if j > 0:
            _sub(note, "chord")
        if p is None:
            _sub(note, "rest")
        elif t.is_drum:
            un = _sub(note, "unpitched")
            step, octv = _DRUM_DISPLAY.get(p, ("E", 5))
            _sub(un, "display-step", step)
            _sub(un, "display-octave", octv)
        else:
            letter, alt, octv = speller.spell(p, chord)
            pe = _sub(note, "pitch")
            _sub(pe, "step", letter)
            if alt:
                _sub(pe, "alter", alt)
            _sub(pe, "octave", octv)
        _sub(note, "duration", dur)
        if p is not None and not t.is_drum:
            if tie_stop:
                _sub(note, "tie", type="stop")
            if tie_start:
                _sub(note, "tie", type="start")
        _sub(note, "voice", 1)
        _sub(note, "type", ftype)
        if dotted:
            _sub(note, "dot")
        if triplet:
            tmod = _sub(note, "time-modification")
            _sub(tmod, "actual-notes", 3)
            _sub(tmod, "normal-notes", 2)
        if p is not None and not t.is_drum and (tie_start or tie_stop):
            nots = _sub(note, "notations")
            if tie_stop:
                _sub(nots, "tied", type="stop")
            if tie_start:
                _sub(nots, "tied", type="start")


# ------------------------------------------------------------------ leitura (validacao)

def read_musicxml(path: str | Path) -> dict:
    """Le o MusicXML gerado e reconstroi notas por parte: {part_id: [(midi, start, dur)]} em
    divisoes, juntando ligaduras; tambem devolve duracao de cada compasso por parte."""
    tree = ET.parse(path)
    root = tree.getroot()
    out: dict[str, list[tuple[int, int, int]]] = {}
    measures: dict[str, list[int]] = {}
    for part in root.findall("part"):
        pid = part.get("id")
        notes: list[list[int]] = []
        open_ties: dict[int, list[int]] = {}
        cursor = 0
        last_start = 0
        mdur: list[int] = []
        for meas in part.findall("measure"):
            m_start = cursor
            for note in meas.findall("note"):
                dur = int(note.findtext("duration"))
                is_chord = note.find("chord") is not None
                start = last_start if is_chord else cursor
                if not is_chord:
                    cursor += dur
                    last_start = start
                pe = note.find("pitch")
                un = note.find("unpitched")
                if pe is None and un is None:
                    continue
                if pe is not None:
                    step = pe.findtext("step")
                    alt = int(pe.findtext("alter") or 0)
                    octv = int(pe.findtext("octave"))
                    midi = (octv + 1) * 12 + _NATURAL[step] + alt
                else:
                    midi = -1  # percussao (sem altura real)
                ties = {x.get("type") for x in note.findall("tie")}
                if "stop" in ties and midi in open_ties:
                    rec = open_ties[midi]
                    rec[2] += dur
                    if "start" not in ties:
                        del open_ties[midi]
                    continue
                rec = [midi, start, dur]
                notes.append(rec)
                if "start" in ties:
                    open_ties[midi] = rec
            mdur.append(cursor - m_start)
        out[pid] = [tuple(n) for n in notes]
        measures[pid] = mdur
    return {"notes": out, "measure_durations": measures,
            "parts": [p.get("id") for p in root.findall("part")]}
