"""Interpretacao deterministica de pedidos em linguagem natural (PT/EN) -> CompositionParams.

Sem LLM: regras e expressoes regulares auditaveis. Tudo que o pedido menciona e o sistema ainda
nao suporta vai para `unsupported` (nunca e ignorado em silencio).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from engines.arrangement.instruments import ENSEMBLES, by_program
from engines.composer.composer import CompositionParams, InstrumentSpec, SectionSpec

PARSER_VERSION = "0.8.0"

_NOTE_PT = {"do": "C", "re": "D", "mi": "E", "fa": "F", "sol": "G", "la": "A", "si": "B"}
_ACC = {"sustenido": "#", "#": "#", "sharp": "#", "-sharp": "#",
        "bemol": "b", "b": "b", "flat": "b", "-flat": "b"}

_MODES = {  # nome normalizado -> escala do scientific_core (somente heptatonicas suportadas)
    "menor harmonica": "harmonic_minor", "harmonic minor": "harmonic_minor",
    "menor melodica": "melodic_minor", "melodic minor": "melodic_minor",
    "dorico": "dorian", "dorian": "dorian", "frigio": "phrygian", "phrygian": "phrygian",
    "lidio": "lydian", "lydian": "lydian", "mixolidio": "mixolydian", "mixolydian": "mixolydian",
    "eolio": "aeolian", "aeolian": "aeolian", "locrio": "locrian", "locrian": "locrian",
    "jonio": "ionian", "ionian": "ionian",
    "maior": "major", "major": "major", "menor": "minor", "minor": "minor",
}
_UNSUPPORTED_SCALES = ("pentatonica", "pentatonic", "blues", "tons inteiros", "whole tone",
                       "octatonica", "octatonic", "cromatica", "chromatic", "microton")

# nome normalizado -> (nome exibido, programa GM, papeis preferidos em ordem)
_INSTRUMENTS: dict[str, tuple[str, int, tuple[str, ...]]] = {
    "piano": ("Piano", 0, ("melody", "harmony")),
    "violoncelo": ("Cello", 42, ("bass", "melody")), "cello": ("Cello", 42, ("bass", "melody")),
    "contrabaixo": ("Contrabass", 43, ("bass",)), "double bass": ("Contrabass", 43, ("bass",)),
    "baixo eletrico": ("Electric Bass", 33, ("bass",)), "baixo": ("Electric Bass", 33, ("bass",)),
    "bass": ("Electric Bass", 33, ("bass",)),
    "cordas": ("Strings", 48, ("harmony",)), "strings": ("Strings", 48, ("harmony",)),
    "violino": ("Violin", 40, ("melody",)), "violin": ("Violin", 40, ("melody",)),
    "viola": ("Viola", 41, ("harmony", "melody")),
    "flauta": ("Flute", 73, ("melody",)), "flute": ("Flute", 73, ("melody",)),
    "clarinete": ("Clarinet", 71, ("melody",)), "clarinet": ("Clarinet", 71, ("melody",)),
    "oboe": ("Oboe", 68, ("melody",)),
    "trompete": ("Trumpet", 56, ("melody",)), "trumpet": ("Trumpet", 56, ("melody",)),
    "saxofone": ("Sax", 65, ("melody",)), "sax": ("Sax", 65, ("melody",)),
    "violao": ("Guitar", 24, ("harmony", "melody")), "guitarra": ("Guitar", 27, ("harmony", "melody")),
    "guitar": ("Guitar", 24, ("harmony", "melody")),
    "orgao": ("Organ", 19, ("harmony",)), "organ": ("Organ", 19, ("harmony",)),
    "harpa": ("Harp", 46, ("harmony", "melody")), "harp": ("Harp", 46, ("harmony", "melody")),
    "pad": ("Synth Pad", 88, ("harmony",)), "sintetizador": ("Synth Lead", 81, ("melody",)),
}
_ENSEMBLE_WORDS = {  # formacoes prontas -> chave de engines.arrangement.instruments.ENSEMBLES
    r"quarteto de cordas|string quartet": "string_quartet",
    r"trio (?:com|de) piano|piano trio": "piano_trio",
    r"quinteto de (?:sopros|madeiras)|(?:wood)?wind quintet": "wind_quintet",
    r"quinteto de metais|brass quintet": "brass_quintet",
    r"orquestra de camara|chamber orchestra": "chamber_orchestra",
}
_DRUM_WORDS = ("bateria", "percussao", "drums", "percussion")
_NO_DRUMS = re.compile(r"\b(sem|without|no)\s+(bateria|percussao|drums|percussion)")


def asks_for_drums(text: str) -> bool:
    """O texto pede bateria/percussao (e nao a recusa)?"""
    t = normalize(text)
    return any(w in t for w in _DRUM_WORDS) and not _NO_DRUMS.search(t)

_NUMBERS = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6,
            "sete": 7, "oito": 8, "nove": 9, "dez": 10, "meia": 0.5, "meio": 0.5,
            "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "half": 0.5}
_NUM = r"(\d+(?:[.,]\d+)?|" + "|".join(sorted(_NUMBERS, key=len, reverse=True)) + ")"

_TEMPO_WORDS = {"muito lento": 60, "lento": 70, "lenta": 70, "slow": 70, "calmo": 76, "calma": 76,
                "moderado": 100, "moderate": 100, "rapido": 132, "rapida": 132, "fast": 132,
                "energetico": 128, "energetica": 128, "agitado": 140}


def normalize(text: str) -> str:
    """minusculas, sem acentos, espacos simples."""
    t = unicodedata.normalize("NFKD", text)
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r"\s+", " ", t).strip()


def _num(tok: str) -> float:
    return float(tok.replace(",", ".")) if tok[0].isdigit() else float(_NUMBERS[tok])


_KEY_PT = re.compile(r"\b(do|re|mi|fa|sol|la|si)( sustenido| bemol|#|b)?\s+(" +
                     "|".join(sorted(_MODES, key=len, reverse=True)) + r")\b")
_KEY_EN = re.compile(r"\b([a-g])(#|b|-sharp|-flat| sharp| flat)?\s+(" +
                     "|".join(sorted(_MODES, key=len, reverse=True)) + r")\b")


def _keys(t: str) -> list[tuple[int, str, str]]:
    """Todas as tonalidades mencionadas: (posicao, tonica, escala)."""
    out = []
    for m in _KEY_PT.finditer(t):
        acc = _ACC.get((m.group(2) or "").strip(), "")
        out.append((m.start(), _NOTE_PT[m.group(1)] + acc, _MODES[m.group(3)]))
    for m in _KEY_EN.finditer(t):
        if any(abs(m.start() - p) < 3 for p, _, _ in out):
            continue
        acc = _ACC.get((m.group(2) or "").strip(), "")
        out.append((m.start(), m.group(1).upper() + acc, _MODES[m.group(3)]))
    return sorted(out)


@dataclass
class ParsedRequest:
    text: str
    params: CompositionParams
    recognized: dict = field(default_factory=dict)
    unsupported: list[str] = field(default_factory=list)
    target_duration_s: float | None = None
    parser_version: str = PARSER_VERSION

    @property
    def actual_duration_s(self) -> float:
        bars = sum(s.bars for s in self.params.form)
        return bars * 4 * 60.0 / self.params.bpm


def _form(total_bars: int, soft_intro: bool, climax: bool, resolution: bool) -> list[SectionSpec]:
    """Distribui compassos em intro/A/B/A2/outro (proporcao 1:2:2:2:1, multiplos de 2)."""
    total_bars = max(16, total_bars)
    unit = total_bars / 8
    sizes = [max(2, 2 * round(unit * w / 2)) for w in (1, 2, 2, 2, 1)]
    sizes[2] += total_bars - sum(sizes)  # ajuste fino no B
    sizes[2] = max(2, sizes[2])
    t = {"intro": 0.15 if soft_intro else 0.25, "A": 0.45, "B": 0.9 if climax else 0.75,
         "A2": 0.55, "outro": 0.1 if resolution else 0.2}
    return [SectionSpec(n, s, t[n]) for n, s in zip(("intro", "A", "B", "A2", "outro"), sizes)]


def parse(text: str, default_seed: int = 42) -> ParsedRequest:
    t = normalize(text)
    p = CompositionParams()
    rec: dict = {}
    unsupported: list[str] = []

    # --- tonalidade e modulacao
    keys = _keys(t)
    mod = re.search(r"modula\w*\s+(?:para|to|em|a)\s+", t)
    main_keys = [k for k in keys if not mod or k[0] < mod.end()]
    if main_keys:
        _, p.key, p.scale = main_keys[0]
        rec["key"] = f"{p.key} {p.scale}"
    if mod:
        target = [k for k in keys if k[0] >= mod.end()]
        if target:
            p.modulation = (target[0][1], target[0][2])
            rec["modulation"] = f"{target[0][1]} {target[0][2]}"
        else:
            unsupported.append("modulacao sem tonalidade-alvo reconhecida")
    for word in _UNSUPPORTED_SCALES:
        if word in t:
            unsupported.append(f"escala '{word}' (compositor atual requer escala heptatonica)")

    # --- andamento
    m = re.search(r"(\d{2,3})\s*(?:bpm|batidas)", t)
    if m:
        p.bpm = float(m.group(1))
        rec["bpm"] = p.bpm
    else:
        for w in sorted(_TEMPO_WORDS, key=len, reverse=True):
            if re.search(rf"\b{w}\b", t):
                p.bpm = float(_TEMPO_WORDS[w])
                rec["bpm"] = f"{p.bpm} ({w})"
                break

    # --- duracao
    target_s = None
    m = re.search(_NUM + r"\s*(?:minutos?|min|minutes?)\b(?:\s+e\s+" + _NUM + r"\s*(?:segundos?|s)\b)?", t)
    if m:
        target_s = _num(m.group(1)) * 60 + (_num(m.group(2)) if m.group(2) else 0)
    else:
        m = re.search(_NUM + r"\s*(?:segundos?|seconds?|seg)\b", t)
        if m:
            target_s = _num(m.group(1))
    m_bars = re.search(r"(\d+)\s*(?:compassos|bars|measures)", t)

    # --- forma e tensao
    soft_intro = bool(re.search(r"introdu\w*\s+(suave|calma|lenta|delicada)|soft intro", t))
    climax = bool(re.search(r"climax|apice|climatic", t))
    resolution = bool(re.search(r"resolu\w*|final (calmo|suave)|resolution", t))
    rec.update({k: v for k, v in (("soft_intro", soft_intro), ("climax", climax),
                                  ("resolution", resolution)) if v})
    if m_bars:
        total = int(m_bars.group(1))
        rec["bars"] = total
    elif target_s:
        total = round(target_s * p.bpm / 60 / 4)
        rec["duration_s"] = target_s
    else:
        total = 32
    p.form = _form(total, soft_intro, climax, resolution)

    # --- harmonia e ritmo
    if re.search(r"dominantes? secundari|secondary dominant", t):
        p.secondary_dominant_prob = 0.6
        rec["secondary_dominants"] = True
    if re.search(r"sem dominantes? secundari|no secondary", t):
        p.secondary_dominant_prob = 0.0
    if re.search(r"substitui\w* de tritono|tritone sub|subv7", t):
        p.tritone_sub_prob = 0.9
        rec["tritone_substitution"] = True
    if re.search(r"sem substitui\w* de tritono|no tritone", t):
        p.tritone_sub_prob = 0.0
    m = re.search(r"polirritmi\w*\s*(?:de\s*)?(\d)\s*[:x/contra ]+\s*(\d)|(\d)\s*:\s*(\d)\s*polyrhythm", t)
    if m:
        a, b = (int(m.group(1)), int(m.group(2))) if m.group(1) else (int(m.group(3)), int(m.group(4)))
        p.polyrhythm = (a, b)
        rec["polyrhythm"] = f"{a}:{b}"
    if re.search(r"desenvolvimento motivico|motivic development|variac", t):
        rec["motivic_development"] = True  # ja nativo no compositor (motivo + variacoes)
    if re.search(r"reharmoniz|neo-?riemann|\bplr\b", t):
        p.plr_reharm_prob = 0.6
        rec["plr_reharmonization"] = True
    if re.search(r"sem reharmoniz", t):
        p.plr_reharm_prob = 0.0
    florid = re.search(r"contraponto florido|florid counterpoint", t) is not None
    if re.search(r"contrapont|contramelodi|counterpoint|countermelody|contracanto", t) and \
            not re.search(r"sem (contrapont|contramelodi)", t):
        p.counterpoint = True
        rec["counterpoint"] = True
    for sp, pat in ((2, r"2a?|2nd|segunda|second"), (3, r"3a?|3rd|terceira|third"),
                    (4, r"4a?|4th|quarta|fourth"), (5, r"5a?|5th|quinta|fifth")):
        if (re.search(rf"\b({pat})\s+(especie|species)\b", t) or (sp == 5 and florid)) and p.counterpoint:
            p.counterpoint_species = sp
            rec["counterpoint_species"] = sp
    for feat, label in ((r"\bletra|lyrics|\bvoz\b|cantad", "voz/letra"),
                        (r"harmonia negativa|negative harmony", "harmonia negativa"),
                        (r"\bmp3\b|\bflac\b", "exportacao MP3/FLAC"),
                        (r"partitura|musicxml|score", "partitura/MusicXML")):
        if re.search(feat, t):
            unsupported.append(f"{label} (ainda nao implementado)")

    # --- instrumentos
    preset = next((key for pat, key in _ENSEMBLE_WORDS.items() if re.search(rf"\b(?:{pat})\b", t)), None)
    found: list[tuple[int, str]] = []
    for name in sorted(_INSTRUMENTS, key=len, reverse=True) if preset is None else ():
        for mm in re.finditer(rf"\b{name}\b", t):
            if not any(s <= mm.start() < s + len(n) for s, n in found):  # evita 'baixo' em 'baixo eletrico'
                found.append((mm.start(), name))
    found.sort()
    if preset is not None:  # formacao pronta: o arranjador distribui as partes
        p.ensemble = list(ENSEMBLES[preset])
        rec["ensemble"] = preset
        p.drums = asks_for_drums(text)
    elif found:
        roles: dict[str, InstrumentSpec] = {}
        pending = []
        for _, name in found:
            disp, prog, prefs = _INSTRUMENTS[name]
            role = next((r for r in prefs if r not in roles), None)
            if role:
                roles[role] = InstrumentSpec(disp, prog)
            else:
                pending.append(InstrumentSpec(disp, prog))
        for role, inst in CompositionParams().instruments.items():
            roles.setdefault(role, inst)
        if p.counterpoint and pending:  # instrumento extra assume a contramelodia
            roles["counterpoint"] = pending.pop(0)
        p.instruments = roles
        rec["instruments"] = {r: i.name for r, i in roles.items()}
        catalog = [by_program(_INSTRUMENTS[name][1]) for _, name in found]
        # mais instrumentos que papeis e todos no catalogo: o arranjador distribui (com pelo menos um
        # instrumento por parte: melodia, harmonia, baixo e, se pedida, contramelodia)
        if pending and all(catalog) and len(catalog) >= 3 + p.counterpoint:
            p.ensemble = [i.key for i in catalog]
            rec["ensemble"] = p.ensemble
            del rec["instruments"]
            pending = []
        if pending:
            unsupported.append(f"instrumentos extras sem papel livre: {', '.join(i.name for i in pending)} "
                               "(arranjo atual: melodia, harmonia, baixo e contramelodia)")
        mentions_drums = any(w in t for w in _DRUM_WORDS)
        p.drums = mentions_drums and not _NO_DRUMS.search(t)
    elif _NO_DRUMS.search(t):
        p.drums = False
    rec["drums"] = p.drums

    # --- seed e titulo
    m = re.search(r"\bseed\s*[:=]?\s*(\d+)", t)
    p.seed = int(m.group(1)) if m else default_seed
    m = re.search(r"(?:titulo|title|chamada)\s*[:=]?\s*[\"']([^\"']+)[\"']", text, re.IGNORECASE)
    p.title = m.group(1) if m else f"Genesis {p.key} {p.scale} #{p.seed}"
    rec["seed"] = p.seed

    return ParsedRequest(text=text, params=p, recognized=rec, unsupported=unsupported,
                         target_duration_s=target_s)
