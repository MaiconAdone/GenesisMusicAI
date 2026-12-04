"""Genesis Arranger: distribui as partes abstratas do compositor (melodia, baixo, contramelodia e a
harmonia em 4 vozes) entre os instrumentos de uma formacao.

Passos (deterministicos):
1. Harmonia: como bloco (para um instrumento polifonico) ou como linhas de voz. Com menos
   instrumentos que vozes, a reducao mantem por acorde as notas mais importantes: 3a, 7a, 5a,
   fundamental (o baixo ja tem a fundamental).
2. Atribuicao linha -> instrumento que preserva a ordem de registro (linhas da mais aguda a mais
   grave para instrumentos do centro de extensao mais agudo ao mais grave; programacao dinamica de
   custo minimo): custo = notas fora da extensao depois do melhor deslocamento de oitava + distancia
   ao centro da extensao + tamanho do deslocamento. Bloco de harmonia so vai para instrumento
   polifonico. Sem a ordem, a atribuicao de custo minimo punha o violoncelo acima da viola.
3. Deslocamentos de oitava escolhidos em conjunto (cada linha: o melhor proprio +- 1 oitava) contra
   cruzamentos entre linhas vizinhas no registro: peso 50 entre melodia, contramelodia e baixo (o
   contraponto continua valido), 20 com o baixo (a harmonia nao desce abaixo dele) e 5 entre as
   demais (a harmonia original ja se sobrepoe a melodia).
4. Nota que ainda sai da extensao vai para outra oitava dentro dela; na melodia, contramelodia e
   baixo, a oitava que nao cruza as linhas vizinhas nem cria salto proibido (contada em
   `folded_notes`).
5. Textura: nas secoes de tensao < THIN_TENSION (introducao/coda) as vozes internas da harmonia
   (voice2 em diante) descansam; ficam melodia, contramelodia, baixo e a voz de cima.
6. Instrumentos livres dobram a melodia (8a acima ou abaixo, o que couber) nas secoes de tensao
   >= DOUBLING_TENSION; fora delas descansam.
"""

from __future__ import annotations

import itertools
from collections import defaultdict
from statistics import median

from core.gmr.schema import ChordEvent, Note, Section, Track
from core.gmr.timeline import sounding_pitch
from engines.arrangement.instruments import CATALOG, Instrument

ENGINE_VERSION = "0.1.0"
DOUBLING_TENSION = 0.6
THIN_TENSION = 0.3
SHIFTS = (-24, -12, 0, 12, 24)
_INF = 1e6
_GAIN = {"melody": 0.9, "bass": 0.8, "counterpoint": 0.6, "harmony": 0.45, "voice": 0.35, "other": 0.5}


def _fit(pitches: list[int], inst: Instrument, shift: int) -> int:
    """Notas fora da extensao com o deslocamento dado."""
    return sum(not inst.low <= p + shift <= inst.high for p in pitches)


def line_cost(pitches: list[int], inst: Instrument, shifts: tuple[int, ...] = SHIFTS) -> tuple[float, int]:
    """(custo, melhor deslocamento entre `shifts`) de uma linha num instrumento."""
    if not pitches:
        return 0.0, shifts[0] if len(shifts) == 1 else 0
    med = median(pitches)
    best = None
    for s in shifts:
        out = _fit(pitches, inst, s)
        c = 10.0 * out / len(pitches) + abs(med + s - inst.center) / 12 + 0.5 * abs(s) / 12
        if best is None or c < best[0]:
            best = (c, s)
    return best


def fold(p: int, inst: Instrument) -> int:
    """Leva a nota para dentro da extensao por oitavas."""
    while p < inst.low:
        p += 12
    while p > inst.high:
        p -= 12
    return p


def harmony_groups(notes: list[Note]) -> list[list[Note]]:
    """Agrupa as notas da harmonia por ataque (cada grupo = um acorde soando), da mais aguda a mais grave."""
    groups: dict[tuple[float, float], list[Note]] = defaultdict(list)
    for n in notes:
        groups[(n.start, n.duration)].append(n)
    return [sorted(g, key=lambda n: -n.pitch) for _, g in sorted(groups.items())]


def _priority(pitch: int, chord: ChordEvent | None) -> float:
    """Importancia da nota no acorde: 3a, 7a, 5a, fundamental (tensoes entre a 5a e a fundamental)."""
    if chord is None:
        return 5.0
    iv = (pitch - chord.root) % 12
    return {3: 0, 4: 0, 10: 1, 11: 1, 9: 1.5, 6: 2, 7: 2, 8: 2, 0: 3}.get(iv, 2.5)


def reduce_voices(groups: list[list[Note]], k: int, chords: list[ChordEvent]) -> list[list[Note]]:
    """k linhas de voz (da mais aguda a mais grave) com as k notas mais importantes de cada acorde."""
    voices: list[list[Note]] = [[] for _ in range(k)]
    for g in groups:
        ch = next((c for c in chords if c.start <= g[0].start < c.start + c.duration), None)
        keep = sorted(sorted(g, key=lambda n: (_priority(int(n.pitch), ch), -n.pitch))[:k],
                      key=lambda n: -n.pitch)
        for v, n in enumerate(keep):
            voices[v].append(n)
    return voices


def _ordered_assignment(lines, insts, fixed: dict[str, int] | None = None
                        ) -> tuple[float, dict[int, int], dict[tuple[int, int], int]]:
    """Linhas (ordenadas pela mediana, aguda -> grave) para instrumentos (ordenados pelo centro da
    extensao) sem inverter a ordem; instrumentos podem sobrar. `fixed`: deslocamento imposto a
    algumas linhas (pelo nome). Devolve custo, {linha: instrumento} e o deslocamento de cada par."""
    fixed = fixed or {}

    def med(a: int) -> float:
        return median([int(n.pitch) for n in lines[a][1]] or [0]) + fixed.get(lines[a][0], 0)

    lo_ = sorted(range(len(lines)), key=lambda a: (-med(a), a))
    io_ = sorted(range(len(insts)), key=lambda b: (-insts[b].center, b))
    cost: dict[tuple[int, int], float] = {}
    shift: dict[tuple[int, int], int] = {}
    for a, (name, notes) in enumerate(lines):
        pitches = [int(n.pitch) for n in notes]
        for b, inst in enumerate(insts):
            if name == "harmony" and not inst.polyphonic:
                cost[a, b], shift[a, b] = _INF, 0
            elif name in fixed:
                cost[a, b], shift[a, b] = line_cost(pitches, inst, (fixed[name],))
            else:
                cost[a, b], shift[a, b] = line_cost(pitches, inst)
    n, m = len(lo_), len(io_)
    f = [[_INF * (n + 1)] * (m + 1) for _ in range(n + 1)]
    for j in range(m + 1):
        f[0][j] = 0.0
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            f[i][j] = min(f[i][j - 1], f[i - 1][j - 1] + cost[lo_[i - 1], io_[j - 1]])
    assign: dict[int, int] = {}
    i, j = n, m
    while i and j:  # reconstrucao
        if f[i][j] == f[i][j - 1]:
            j -= 1
        else:
            assign[lo_[i - 1]] = io_[j - 1]
            i, j = i - 1, j - 1
    return f[n][m], assign, shift


def _joint_shifts(lines, insts, assign, shift, fixed: dict[str, int] | None = None) -> dict[int, int]:
    """Deslocamento de cada linha atribuida, minimizando notas fora da extensao, afastamento do melhor
    deslocamento individual e cruzamentos entre linhas vizinhas (ordem pela mediana original)."""
    used = sorted(assign, key=lambda a: (-median([int(n.pitch) for n in lines[a][1]] or [0]), a))
    pitches = {a: [int(n.pitch) for n in lines[a][1]] for a in used}
    fixed = fixed or {}
    cands = {a: [fixed[lines[a][0]]] if lines[a][0] in fixed else [shift[a, assign[a]] + d for d in (-12, 0, 12)]
             for a in used}
    core = {"melody", "counterpoint", "bass"}
    cache: dict[tuple[int, int, int], int] = {}

    def cross(up: int, lo: int, d: int) -> int:  # depende so do deslocamento relativo
        if (up, lo, d) not in cache:
            cache[(up, lo, d)] = _crossings(lines[up][1], lines[lo][1], d, 0)
        return cache[(up, lo, d)]

    def weight(up: int, lo: int) -> float:
        names = {lines[up][0], lines[lo][0]}
        return 50.0 if names <= core else (20.0 if "bass" in names else 5.0)

    pair = [a for a in used if lines[a][0] in ("melody", "counterpoint")]

    def score(combo) -> float:
        sh_of = dict(zip(used, combo, strict=True))
        if len(pair) == 2 and sh_of[pair[0]] != sh_of[pair[1]]:
            return _INF  # contramelodia e melodia andam juntas: intervalos (8a x unissono) preservados
        c = 0.0
        for a, sh in zip(used, combo, strict=True):
            c += 10.0 * _fit(pitches[a], insts[assign[a]], sh) + abs(sh - shift[a, assign[a]]) / 12
        for (up, s_up), (lo, s_lo) in itertools.pairwise(zip(used, combo, strict=True)):
            c += weight(up, lo) * cross(up, lo, s_up - s_lo)
        return c

    best = min(itertools.product(*(cands[a] for a in used)), key=score) if used else ()
    return dict(zip(used, best, strict=True))


def _crossings(upper: list[Note], lower: list[Note], du: int, dl: int) -> int:
    """Ataques em que a linha de cima (deslocada du) fica abaixo da de baixo (deslocada dl)."""
    c = 0
    for n in upper:
        q = sounding_pitch(lower, n.start)
        c += q is not None and n.pitch + du < q + dl
    for n in lower:
        q = sounding_pitch(upper, n.start)
        c += q is not None and q + du < n.pitch + dl
    return c


_LEAPS = {0, 1, 2, 3, 4, 5, 7, 8, 12}  # saltos permitidos no contraponto (species.ALLOWED_LEAPS)


def _moved(notes: list[Note], shift: int, inst: Instrument, above=None, below=None,
           leaps: set[int] | None = None) -> tuple[list[Note], int]:
    """Aplica o deslocamento; nota fora da extensao vai para a oitava (dentro dela) que evita cruzar as
    linhas vizinhas (`above`/`below`: notas ja deslocadas) e saltos fora de `leaps` desde a nota
    anterior; sem vizinhas, a mais proxima. Devolve as notas e quantas mudaram de oitava."""
    out, folded = [], 0
    prev = t_prev = None
    for n in sorted(notes, key=lambda n: n.start):
        p0 = int(n.pitch) + shift
        p = p0
        if not inst.low <= p0 <= inst.high:
            cands = [q for q in range(p0 - 48, p0 + 49, 12) if inst.low <= q <= inst.high]

            def bad(q, n=n, prev=prev, p0=p0, t_prev=t_prev):
                c = 0
                hi = sounding_pitch(above, n.start) if above else None
                lo = sounding_pitch(below, n.start) if below else None
                c += 10 * ((hi is not None and q > hi) + (lo is not None and q < lo))
                for other in (above, below):  # 5a/8a por movimento direto criada pela troca
                    if other is None or prev is None or t_prev is None:
                        continue
                    o1, o0 = sounding_pitch(other, n.start), sounding_pitch(other, t_prev)
                    if o1 is None or o0 is None or o1 == o0 or q == prev:
                        continue
                    if (q - o1) % 12 in (0, 7) and (q - prev) * (o1 - o0) > 0:  # paralela ou direta
                        c += 10
                if prev is not None and leaps is not None and abs(q - prev) not in leaps:
                    c += 5
                return c, abs(q - p0)

            p = min(cands, key=bad) if cands else fold(p0, inst)
            folded += 1
        prev, t_prev = p, n.start
        out.append(n.model_copy(update={"pitch": p, "frequency": round(440.0 * 2 ** ((p - 69) / 12), 4),
                                        "pitch_class": p % 12}))
    return out, folded


def arrange(parts: dict[str, list[Note]], ensemble: list[str], sections: list[Section],
            chords: list[ChordEvent]) -> tuple[list[Track], dict]:
    """Distribui `parts` (chaves: melody, bass, harmony, counterpoint opcional) entre os instrumentos
    de `ensemble` (chaves de CATALOG, repeticoes permitidas). Devolve as faixas (sem bateria) e o
    relatorio do arranjo."""
    unknown = [k for k in ensemble if k not in CATALOG]
    if unknown:
        raise ValueError(f"instrumentos fora do catalogo: {unknown}")
    if not ensemble:
        raise ValueError("formacao vazia")
    insts = [CATALOG[k] for k in ensemble]
    main = [r for r in ("melody", "bass", "counterpoint") if parts.get(r)]
    groups = harmony_groups(parts.get("harmony", []))
    options: list[tuple[str, list[tuple[str, list[Note]]]]] = []
    k = max(0, min(4, len(insts) - len(main)))
    if groups and k:
        voices = reduce_voices(groups, k, chords)
        options.append(("voices", [(f"voice{v + 1}", line) for v, line in enumerate(voices)]))
    if groups and any(i.polyphonic for i in insts) and len(insts) > len(main):
        options.append(("block", [("harmony", [n for g in groups for n in g])]))
    if not options:
        options.append(("none", []))

    # com contramelodia, melodia e contramelodia recebem o mesmo deslocamento (intervalos preservados),
    # escolhido para que nenhuma das duas precise dobrar notas fora da extensao (dobrar uma nota do
    # cantus firmus muda o movimento entre as vozes e cria paralelas/cruzamentos)
    pair = "counterpoint" in main
    best = None
    for fx in ([{"melody": d, "counterpoint": d} for d in (0, -12, 12, -24, 24)] if pair else [None]):
        for mode, harm in options:
            lines = [(r, parts[r]) for r in main] + harm
            total, assign, shift = _ordered_assignment(lines, insts, fx)
            shifts = _joint_shifts(lines, insts, assign, shift, fx)
            core_out = sum(_fit([int(n.pitch) for n in lines[a][1]], insts[b], shifts[a])
                           for a, b in assign.items() if lines[a][0] in ("melody", "counterpoint"))
            key = (core_out > 0, total)
            if best is None or key < best[0]:
                best = (key, mode, lines, assign, shifts)
    _, mode, lines, assign, shifts = best
    by_inst: dict[int, tuple[str, list[Note]]] = {}
    folded: dict[str, int] = {}
    quiet = [s for s in sections if s.tension < THIN_TENSION]
    thinned: list[str] = []
    core = ("melody", "counterpoint", "bass")
    line_of = {lines[a][0]: a for a in assign}
    shifted = {nm: [n.model_copy(update={"pitch": n.pitch + shifts[line_of[nm]]}) for n in lines[line_of[nm]][1]]
               for nm in core if nm in line_of}
    for a, b in assign.items():
        name, notes = lines[a]
        if name.startswith("voice") and name != "voice1" and quiet:
            notes = [n for n in notes
                     if not any(s.start_bar * 4 <= n.start < (s.start_bar + s.bars) * 4 for s in quiet)]
            thinned.append(name)
        if name in core:
            present = [nm for nm in core if nm in shifted]
            i = present.index(name)
            above = shifted[present[i - 1]] if i > 0 else None
            below = shifted[present[i + 1]] if i + 1 < len(present) else None
            moved, f = _moved(notes, shifts[a], insts[b], above, below,
                              _LEAPS if name == "counterpoint" else set(range(13)))
        else:
            moved, f = _moved(notes, shifts[a], insts[b])
        by_inst[b] = (name, moved)
        folded[name] = f
    # instrumentos livres dobram a melodia nas secoes de tensao alta
    melody = parts.get("melody", [])
    loud = [s for s in sections if s.tension >= DOUBLING_TENSION]
    doubling: dict[str, list[str]] = {}
    for b, inst in enumerate(insts):
        if b in by_inst:
            continue
        span = [n for n in melody for s in loud if s.start_bar * 4 <= n.start < (s.start_bar + s.bars) * 4]
        if not span:
            continue
        pitches = [int(n.pitch) for n in span]
        s = min((-12, 12, -24, 24), key=lambda d: (_fit(pitches, inst, d), abs(d)))
        moved, f = _moved(span, s, inst)
        by_inst[b] = ("doubling", moved)
        folded[f"doubling:{inst.name}"] = f
        doubling[f"{inst.name} #{b + 1}"] = [x.name for x in loud]

    from engines.composer.composer import timbre_for  # tardio: o compositor importa este modulo

    tracks: list[Track] = []
    channels = [c for c in range(16) if c != 9]
    assignment = {}
    for b, inst in enumerate(insts):
        if b not in by_inst or not by_inst[b][1]:
            assignment[f"{inst.name} #{b + 1}"] = "rest"
            continue
        name, notes = by_inst[b]
        role = {"melody": "melody", "bass": "bass", "counterpoint": "counterpoint",
                "harmony": "harmony", "doubling": "other"}.get(name, "harmony")
        gain = _GAIN["voice" if name.startswith("voice") else role]
        tracks.append(Track(name=inst.name, role=role, program=inst.program, channel=channels[len(tracks)],
                            timbre=timbre_for(inst.program, role), gain=gain,
                            notes=sorted(notes, key=lambda n: (n.start, -n.pitch))))
        assignment[f"{inst.name} #{b + 1}"] = name
    report = {"engine": ENGINE_VERSION, "ensemble": list(ensemble), "harmony_mode": mode,
              "assignment": assignment,
              "octave_shifts": {lines[a][0]: shifts[a] for a in assign},
              "folded_notes": folded, "doubling": doubling,
              "thinned": {"lines": thinned, "sections": [s.name for s in quiet]},
              "dropped": [lines[a][0] for a in range(len(lines)) if a not in assign]}
    return tracks, report
