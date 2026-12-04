"""Verificacao independente da contramelodia (achado da auditoria de 2026-12-04).

O Critico reverifica o contraponto com as mesmas funcoes de regra que o geraram; "0 violacoes" ali
prova coerencia interna, nao correcao. Este teste reimplementa, sem importar `engines.counterpoint`,
as regras essenciais diretamente sobre as notas da GMR (melodia, baixo e contramelodia):
consonancia nos ataques fortes, tratamento da dissonancia no tempo fraco (passagem; bordadura e
cambiata na 3a especie), retardos da 4a especie, saltos proibidos, cruzamento e 5as/8as paralelas
com o baixo.
"""

import pytest

from engines.composer.composer import CompositionParams, compose

CONS = {0, 3, 4, 7, 8, 9}
EPS = 1e-6


def _sounding(notes, t):
    """Nota de inicio mais recente <= t que ainda soa em t (folga de 0,06 para o legato de 0,95).
    Escrita de forma propria (sem bisect nem `core.gmr.timeline`)."""
    best = None
    for n in notes:
        if n.start <= t + EPS and (best is None or n.start > best.start):
            best = n
    if best is None or t >= best.start + best.duration + 0.06:
        return None
    return int(best.pitch)


def _end(n):  # fim nominal (a sintese aplica legato de 0,95)
    return n.start + n.duration / 0.95


def _violations(g, species):
    tr = {t.role: t for t in g.tracks}
    mel, bass = tr["melody"].notes, tr["bass"].notes
    cps = sorted(tr["counterpoint"].notes, key=lambda n: n.start)
    step = 4.0 if species in (3, 5) else 2.0
    errs = []

    def contiguous(a, b):
        return abs(_end(a) - b.start) < EPS

    for i, n in enumerate(cps):
        m = _sounding(mel, n.start)
        if m is None:
            errs.append(("sem_melodia", n.start))
            continue
        if n.pitch > m:
            errs.append(("cruzamento", n.start))
        prev = cps[i - 1] if i and contiguous(cps[i - 1], n) else None
        nxt = cps[i + 1] if i + 1 < len(cps) and contiguous(n, cps[i + 1]) else None
        strong = abs(n.start / step - round(n.start / step)) < EPS
        if prev is not None:
            leap = abs(n.pitch - prev.pitch)
            if leap > 12 or leap in (6, 10, 11):
                errs.append(("salto_proibido", n.start, leap))
            # sonoridade imediatamente anterior ao ataque (a nota anterior pode estar ligada sobre
            # outra nota do baixo) -> sonoridade do ataque
            bp, bn = _sounding(bass, max(prev.start, n.start - 0.25)), _sounding(bass, n.start)
            if bp is not None and bn is not None:
                i0, i1 = (prev.pitch - bp) % 12, (n.pitch - bn) % 12
                if i0 == i1 and i1 in (0, 7) and (n.pitch - prev.pitch) * (bn - bp) > 0:
                    errs.append(("paralela_com_baixo", n.start))
        if (m - n.pitch) % 12 in CONS:
            continue
        if strong or species in (1, 4) or (species == 5 and _end(n) - n.start > 1 + EPS):
            errs.append(("ataque_dissonante", n.start, species))
            continue
        if prev is None or nxt is None:
            errs.append(("dissonancia_sem_vizinhos", n.start))
            continue
        d0, d1 = n.pitch - prev.pitch, nxt.pitch - n.pitch
        passing = 1 <= abs(d0) <= 2 and 1 <= abs(d1) <= 2 and d0 * d1 > 0
        neighbor = species in (3, 5) and 1 <= abs(d0) <= 2 and nxt.pitch == prev.pitch
        cambiata = species == 3 and d0 in (-1, -2) and d1 in (-3, -4)
        if not (passing or neighbor or cambiata):
            errs.append(("dissonancia_mal_tratada", n.start, d0, d1))
    if species == 5:
        errs += _fifth_extra(mel, cps, contiguous)
    if species == 4:  # nota que atravessa um tempo forte (ligadura): consonante ou retardo 2-3
        for i, n in enumerate(cps):
            t = (int(n.start / step) + 1) * step
            if not (n.start + EPS < t < _end(n) - EPS):
                continue
            m = _sounding(mel, t)
            if m is None or (m - n.pitch) % 12 in CONS:
                continue
            nxt = cps[i + 1] if i + 1 < len(cps) else None
            ok = ((m - n.pitch) % 12 in (1, 2) and nxt is not None and abs(nxt.start - _end(n)) < EPS
                  and n.pitch - nxt.pitch in (1, 2)
                  and (_sounding(mel, nxt.start) - nxt.pitch) % 12 in CONS)
            if not ok:
                errs.append(("retardo_invalido", t))
    return errs, len(cps)


def _fifth_extra(mel, cps, contiguous):
    """5a especie: colcheias por grau conjunto; nota sustentada consonante em cada tempo em que soa,
    salvo retardo 2-3 depois da barra, resolvido por grau descendente numa consonancia."""
    errs = []
    for i, n in enumerate(cps):
        prev = cps[i - 1] if i and contiguous(cps[i - 1], n) else None
        nxt = cps[i + 1] if i + 1 < len(cps) and contiguous(n, cps[i + 1]) else None
        if abs(_end(n) - n.start - 0.5) < EPS:
            for o in (prev, nxt):
                if o is not None and not 1 <= abs(o.pitch - n.pitch) <= 2:
                    errs.append(("colcheia_sem_grau_conjunto", n.start))
        t = int(n.start) + 1.0
        while t < _end(n) - EPS:
            m = _sounding(mel, t)
            iv = None if m is None else (m - n.pitch) % 12
            if iv is not None and iv not in CONS:
                crossed = int(n.start / 4.0) < int(t / 4.0 + EPS)  # passou por uma barra
                ok = (crossed and iv in (1, 2) and nxt is not None and n.pitch - nxt.pitch in (1, 2)
                      and (_sounding(mel, nxt.start) - nxt.pitch) % 12 in CONS)
                if not ok:
                    errs.append(("sustentada_dissonante", t, iv))
            t += 1.0
    return errs


@pytest.mark.parametrize("species", [1, 2, 3, 4, 5])
def test_countermelody_passes_independent_rules(species):
    total = 0
    for key, scale, mod in (("D", "minor", ("F", "major")), ("C", "major", None),
                            ("A", "harmonic_minor", ("E", "minor"))):
        for seed in range(5):
            g = compose(CompositionParams(key=key, scale=scale, seed=seed, counterpoint=True,
                                          counterpoint_species=species, modulation=mod))
            errs, n = _violations(g, species)
            assert errs == [], (key, seed, errs[:5])
            total += n
    assert total > 500


def test_independent_checker_catches_planted_errors():
    g = compose(CompositionParams(seed=3, counterpoint=True, counterpoint_species=2))
    cps = sorted(next(t for t in g.tracks if t.role == "counterpoint").notes, key=lambda n: n.start)
    cps[len(cps) // 2].pitch += 6
    errs, _ = _violations(g, 2)
    assert errs
