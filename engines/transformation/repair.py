"""Reparo local de candidatos (Genesis Brain): transforma em vez de regerar.

`smooth_leaps`: em tempos fracos, troca a nota de um salto (≥ `min_leap` semitons vindo da nota
anterior) por uma nota da escala da região tonal entre a anterior e a seguinte, quando isso reduz o
percurso melódico. Tempos fortes (ancorados em notas do acorde), primeira e última nota não mudam.
Não se aplica quando há contramelodia (ela foi resolvida contra a melodia original).
"""

from __future__ import annotations

import hashlib

from core.gmr.schema import GMR
from scientific_core.music_theory.scales import Scale

REPAIR_VERSION = "0.1.0"


def _scale_at(g: GMR, beat: float, bpb: float = 4.0) -> Scale:
    bar = int(beat // bpb)
    for r in g.key_regions:
        if r.start_bar <= bar < r.start_bar + r.bars:
            return Scale(r.tonic, r.scale)
    return Scale(g.key_tonic, g.scale)


def smooth_leaps(g: GMR, min_leap: int = 5, max_changes: int | None = None) -> tuple[GMR, dict]:
    """Retorna (cópia reparada, relatório). A GMR original não é alterada."""
    if any(t.role == "counterpoint" for t in g.tracks):
        return g, {"operator": "smooth_leaps", "applied": False, "reason": "contramelodia presente",
                   "changes": 0}
    out = g.model_copy(deep=True)
    mel = next((t for t in out.tracks if t.role == "melody"), None)
    if mel is None or len(mel.notes) < 3:
        return g, {"operator": "smooth_leaps", "applied": False, "reason": "sem melodia",
                   "changes": 0}
    notes = sorted(mel.notes, key=lambda n: n.start)
    changes = []
    for i in range(1, len(notes) - 1):
        if max_changes is not None and len(changes) >= max_changes:
            break
        prev, cur, nxt = notes[i - 1], notes[i], notes[i + 1]
        if abs(cur.start % 2.0) < 1e-9:  # tempo forte: preserva a âncora harmônica
            continue
        p, c, q = int(prev.pitch), int(cur.pitch), int(nxt.pitch)
        if abs(c - p) < min_leap:
            continue
        lo, hi = sorted((p, q))
        sc = _scale_at(out, cur.start)
        cands = [m for m in range(lo + 1, hi) if sc.contains(m)] if hi - lo >= 2 else \
            [m for m in (p - 2, p - 1, p + 1, p + 2) if sc.contains(m)]
        if not cands:
            continue
        mid = (p + q) / 2
        new = min(cands, key=lambda m: (abs(m - mid), m))
        if abs(new - p) + abs(q - new) >= abs(c - p) + abs(q - c):
            continue
        changes.append({"start": cur.start, "from": c, "to": new})
        cur.pitch = float(new)
        if cur.pitch_class is not None:
            cur.pitch_class = new % 12
        if cur.frequency is not None:
            cur.frequency = round(440.0 * 2 ** ((new - 69) / 12), 4)
    mel.notes = notes
    report = {"operator": "smooth_leaps", "version": REPAIR_VERSION, "applied": bool(changes),
              "changes": len(changes), "min_leap": min_leap, "source_id": g.id,
              "detail": changes[:20]}
    if changes:  # conteúdo novo ⇒ id novo (a memória não confunde com o original)
        out.id = hashlib.sha1(f"{g.id}|smooth_leaps|{min_leap}".encode()).hexdigest()[:12]
        out.constraints["repair"] = {k: v for k, v in report.items() if k != "detail"}
    return out, report
