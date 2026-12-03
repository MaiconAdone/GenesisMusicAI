"""Sessões de comparação A/B cegas (MASTER_PROMPT §19, §23): coletar avaliações humanas sem viés.

Cada par compara dois níveis de um único fator (ex.: ritmo "cells" × "neural") com a mesma
tonalidade, andamento e seed; a ordem A/B é sorteada por `random.Random(seed)`. A chave fica só na
memória (servidor) e é revelada quando todos os pares foram avaliados. As avaliações recebem as
etiquetas "ab_blind", "ab:<sessão>" e o fator, para que a validação do Crítico possa usar só elas.
"""

from __future__ import annotations

import hashlib
import random
from math import comb
from statistics import mean

from core.memory.store import CRITERIA, GenesisMemory
from engines.composer.composer import CompositionParams, compose
from engines.critic.metrics import evaluate

AB_VERSION = "0.1.0"
FACTORS: dict[str, tuple[str, str]] = {
    "rhythm_model": ("cells", "neural"),
    "harmony_model": ("heuristic", "pop909"),
}
KEYS = (("C", "major"), ("A", "minor"), ("G", "major"), ("E", "minor"),
        ("F", "major"), ("D", "minor"), ("D", "major"), ("B", "minor"))
TAG = "ab_blind"
MIN_PAIRS_FOR_CONCLUSION = 10


def session_id(factor: str, n_pairs: int, seed: int, bpm: float) -> str:
    h = hashlib.sha256(f"{AB_VERSION}|{factor}|{n_pairs}|{seed}|{bpm}".encode()).hexdigest()
    return f"ab-{h[:10]}"


def plan_pairs(factor: str, n_pairs: int, seed: int, bpm: float = 100) -> list[dict]:
    """Plano determinístico: tonalidade, seed da composição e ordem dos níveis de cada par."""
    if factor not in FACTORS:
        raise ValueError(f"fator deve ser um de {sorted(FACTORS)}")
    if not 1 <= n_pairs <= 30:
        raise ValueError("n_pairs deve estar entre 1 e 30")
    rng = random.Random(seed)
    lo, hi = FACTORS[factor]
    plan = []
    for i in range(n_pairs):
        key, scale = KEYS[rng.randrange(len(KEYS))]
        comp_seed = rng.randrange(1, 1_000_000)
        flip = rng.random() < 0.5
        plan.append({"index": i, "key": key, "scale": scale, "bpm": bpm, "seed": comp_seed,
                     "A_level": hi if flip else lo, "B_level": lo if flip else hi})
    return plan


def create_session(mem: GenesisMemory, factor: str, n_pairs: int, seed: int, bpm: float = 100,
                   available: tuple[str, ...] | None = None) -> dict:
    """Compõe os pares e grava a sessão. Mesmos argumentos → mesma sessão (idempotente)."""
    sid = session_id(factor, n_pairs, seed, bpm)
    existing = mem.get_ab_session(sid)
    if existing is not None:
        return existing
    plan = plan_pairs(factor, n_pairs, seed, bpm)
    if available is not None:
        missing = [lv for lv in FACTORS[factor] if lv not in available]
        if missing:
            raise ValueError(f"modelo(s) indisponível(is) para {factor}: {missing}")
    pairs = []
    for p in plan:
        ids = {}
        for side in ("A", "B"):
            params = CompositionParams(key=p["key"], scale=p["scale"], bpm=p["bpm"], seed=p["seed"],
                                       title=f"A/B cego {sid} par {p['index'] + 1}")
            setattr(params, factor, p[f"{side}_level"])
            g = compose(params)
            g.metrics = evaluate(g)
            ids[side] = mem.record_composition(g, {})
        if ids["A"] == ids["B"]:
            raise RuntimeError("os dois lados do par geraram a mesma composição")
        pairs.append({**p, **ids, "rated": False, "preference": None, "overall": None})
    mem.create_ab_session(sid, factor, seed, {"n_pairs": n_pairs, "bpm": bpm,
                                              "levels": list(FACTORS[factor]),
                                              "ab_version": AB_VERSION}, pairs)
    return mem.get_ab_session(sid)


def public_view(s: dict) -> dict:
    """O que a interface pode ver. Sessão aberta: nada que identifique o nível de cada lado."""
    closed = s["status"] == "closed"
    pairs = []
    for p in s["pairs"]:
        item = {"index": p["index"], "key": p["key"], "scale": p["scale"], "bpm": p["bpm"],
                "rated": p["rated"]}
        if closed:
            item |= {k: p[k] for k in ("A", "B", "A_level", "B_level", "preference", "overall",
                                       "seed")}
        pairs.append(item)
    return {"id": s["id"], "factor": s["factor"], "status": s["status"],
            "created_at": s["created_at"], "n_pairs": len(pairs),
            "n_rated": sum(p["rated"] for p in s["pairs"]), "pairs": pairs,
            "results": s.get("results") if closed else None}


def sign_test_p(wins: int, losses: int) -> float | None:
    """Teste do sinal exato bilateral (empates excluídos)."""
    n = wins + losses
    if n == 0:
        return None
    k = min(wins, losses)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def summarize(s: dict) -> dict:
    lo, hi = s["config"]["levels"]
    rated = [p for p in s["pairs"] if p["rated"]]

    def level_of(p, side):
        return p[f"{side}_level"]

    scores = {lo: [], hi: []}
    prefs = {lo: 0, hi: 0, "none": 0}
    diffs = []  # hi − lo na nota geral
    for p in rated:
        by_level = {level_of(p, side): p["overall"][side] for side in ("A", "B")}
        scores[lo].append(by_level[lo])
        scores[hi].append(by_level[hi])
        diffs.append(by_level[hi] - by_level[lo])
        prefs[level_of(p, p["preference"]) if p["preference"] in ("A", "B") else "none"] += 1
    p_pref = sign_test_p(prefs[hi], prefs[lo])
    pos, neg = sum(d > 0 for d in diffs), sum(d < 0 for d in diffs)
    n = len(rated)
    if n < MIN_PAIRS_FOR_CONCLUSION:
        conclusion = f"inconclusivo: {n} pares (< {MIN_PAIRS_FOR_CONCLUSION})"
    elif p_pref is not None and p_pref < 0.05:
        conclusion = f"preferência por {hi if prefs[hi] > prefs[lo] else lo} (teste do sinal p={p_pref:.3f})"
    else:
        conclusion = "sem diferença detectável na preferência"
    return {
        "n_pairs": n, "levels": [lo, hi],
        "mean_overall": {lv: (round(mean(v), 3) if v else None) for lv, v in scores.items()},
        "preference": prefs, "preference_sign_test_p": p_pref,
        "overall_diff": {"mean": round(mean(diffs), 3) if diffs else None, "positive": pos,
                         "negative": neg, "zero": n - pos - neg,
                         "sign_test_p": sign_test_p(pos, neg)},
        "conclusion": conclusion,
    }


def rate_pair(mem: GenesisMemory, sid: str, index: int, a: dict, b: dict, preference: str,
              comment: str | None = None, evaluator: str = "user") -> dict:
    """Grava as notas dos dois lados; ao avaliar o último par fecha a sessão e registra o
    experimento. `a`/`b`: notas 1–5 por critério ("overall" obrigatório)."""
    s = mem.get_ab_session(sid)
    if s is None:
        raise KeyError(f"sessão {sid!r} não encontrada")
    if s["status"] != "open":
        raise ValueError("sessão já encerrada")
    if not 0 <= index < len(s["pairs"]):
        raise ValueError("par inexistente")
    p = s["pairs"][index]
    if p["rated"]:
        raise ValueError("par já avaliado")
    if preference not in ("A", "B", "none"):
        raise ValueError("preference deve ser 'A', 'B' ou 'none'")
    for scores in (a, b):
        unknown = set(scores) - set(CRITERIA)
        if unknown or "overall" not in scores:
            raise ValueError(f"notas inválidas: {sorted(unknown) or 'overall ausente'}")
        bad = [k for k, v in scores.items()
               if v is not None and not (isinstance(v, int) and 1 <= v <= 5)]
        if bad:  # valida antes de gravar qualquer lado (nada de par meio avaliado)
            raise ValueError(f"notas devem ser inteiros de 1 a 5: {bad}")
    tags = [TAG, f"ab:{sid}", s["factor"]]
    for side, scores in (("A", a), ("B", b)):
        overall = scores["overall"]
        rest = {k: v for k, v in scores.items() if k != "overall" and v is not None}
        mem.add_evaluation(p[side], overall, evaluator=evaluator, tags=tags, comment=comment, **rest)
    p.update(rated=True, preference=preference, overall={"A": a["overall"], "B": b["overall"]})
    if all(q["rated"] for q in s["pairs"]):
        s["status"] = "closed"
        s["results"] = summarize(s)
        lo, hi = s["config"]["levels"]
        mem.record_experiment(f"ab_blind_{s['factor']}",
                              f"Em audição cega, '{hi}' é preferido a '{lo}'.",
                              {"session": sid, "seed": s["seed"], **s["config"]}, s["results"],
                              s["results"]["conclusion"])
        mem.update_ab_session(sid, s["pairs"], "closed", s["results"])
    else:
        mem.update_ab_session(sid, s["pairs"])
    return public_view(s)
