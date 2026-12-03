"""Genesis Brain v0.1: orquestrador determinístico por máquina de estados explícita.

Fluxo: INTERPRET → PLAN → GENERATE → EVALUATE → (GENERATE … | SELECT) → RECORD → DONE.
Agentes são funções/ferramentas sobre um quadro compartilhado (sem LLM): Conductor (este módulo),
Composer (engines/composer), Critic (engines/critic), Resource Manager (core/brain/resources) e
memória (core/memory). Limites rígidos de candidatos, rodadas e tempo impedem ciclos infinitos.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field, replace
from enum import Enum

from core.brain.resources import Resources, detect
from core.gmr.schema import GMR
from core.memory.store import GenesisMemory, features_of
from core.reasoning.nl_parser import ParsedRequest, parse
from engines.composer.composer import CompositionParams, compose
from engines.critic.metrics import evaluate
from engines.critic.score import SCORE_VERSION, CriticProfile, Score, score
from engines.transformation.repair import smooth_leaps

BRAIN_VERSION = "0.1.0"


class State(Enum):
    INTERPRET = "interpret"
    PLAN = "plan"
    GENERATE = "generate"
    EVALUATE = "evaluate"
    REPAIR = "repair"
    SELECT = "select"
    RECORD = "record"
    DONE = "done"


TRANSITIONS: dict[State, set[State]] = {
    State.INTERPRET: {State.PLAN},
    State.PLAN: {State.GENERATE},
    State.GENERATE: {State.EVALUATE},
    State.EVALUATE: {State.GENERATE, State.SELECT, State.REPAIR},
    State.REPAIR: {State.EVALUATE},
    State.SELECT: {State.RECORD, State.DONE},
    State.RECORD: {State.DONE},
    State.DONE: set(),
}


@dataclass(frozen=True)
class BrainConfig:
    candidates_per_round: int = 4
    max_rounds: int = 3
    time_budget_s: float = 60.0
    target_objective: float = 0.85     # para de gerar se o melhor válido atingir este valor
    explore_models: bool = True        # alternar modelos harmônicos/rítmicos disponíveis
    preference_min_n: int = 3          # avaliações mínimas por característica para influir
    preference_weight: float = 0.2
    repair: bool = False               # reparo local do melhor candidato a cada rodada
    repair_min_leap: int = 5
    profile: CriticProfile = field(default_factory=CriticProfile)


@dataclass
class Candidate:
    index: int
    params: CompositionParams
    gmr: GMR | None = None
    score: Score | None = None
    seconds: float = 0.0
    error: str | None = None
    origin: str = "generate"           # "generate" | "repair:<índice de origem>"
    repair: dict | None = None

    def summary(self) -> dict:
        s = self.score
        return {"index": self.index, "seed": self.params.seed,
                "harmony_model": self.params.harmony_model,
                "rhythm_model": self.params.rhythm_model, "seconds": round(self.seconds, 3),
                "error": self.error, "origin": self.origin,
                "repair_changes": None if self.repair is None else self.repair["changes"],
                **({} if s is None else {"passes": s.passes_constraints, "total": s.total,
                                         "objective": s.objective, "preference": s.preference,
                                         "failed": list(s.failed_constraints),
                                         "components": s.components})}


@dataclass
class BrainResult:
    best: Candidate
    candidates: list[Candidate]
    trace: list[dict]
    resources: Resources
    request: ParsedRequest | None
    stop_reason: str
    memory_id: str | None = None

    def report(self) -> dict:
        return {"brain_version": BRAIN_VERSION, "score_version": SCORE_VERSION,
                "stop_reason": self.stop_reason, "chosen": self.best.index,
                "resources": {"harmony_models": list(self.resources.harmony_models),
                              "rhythm_models": list(self.resources.rhythm_models),
                              "notes": list(self.resources.notes)},
                "candidates": [c.summary() for c in self.candidates], "trace": self.trace}


def preference_bonus(g: GMR, summary: dict | None, min_n: int) -> float:
    """Média, sobre as características da composição com n ≥ min_n avaliações, de
    (média 'overall' da característica − média geral) / 2, limitada a [−1, 1]; 0 sem dados."""
    if not summary or not summary.get("evaluations"):
        return 0.0
    ref = summary["criteria_mean"].get("overall")
    if ref is None:
        return 0.0
    vals = []
    for feat, val in features_of(g).items():
        st = summary["by_feature"].get(feat, {}).get(str(val))
        if st and st["n"] >= min_n:
            vals.append((st["mean_overall"] - ref) / 2)
    return max(-1.0, min(1.0, sum(vals) / len(vals))) if vals else 0.0


class GenesisBrain:
    def __init__(self, config: BrainConfig | None = None, memory: GenesisMemory | None = None,
                 resources: Resources | None = None, clock=time.perf_counter):
        self.cfg = config or BrainConfig()
        self.memory = memory
        self.resources = resources
        self.clock = clock
        self.trace: list[dict] = []
        self.state = State.INTERPRET
        self._t0 = 0.0

    # ----------------------------------------------------------------- máquina de estados
    def _go(self, new: State, **info) -> None:
        if new not in TRANSITIONS[self.state]:
            raise RuntimeError(f"transição inválida {self.state.value} → {new.value}")
        self.state = new
        self.trace.append({"state": new.value, "t": round(self.clock() - self._t0, 3), **info})

    def _elapsed(self) -> float:
        return self.clock() - self._t0

    # ----------------------------------------------------------------- agentes
    def _plan(self, base: CompositionParams, fixed: set[str]) -> list[CompositionParams]:
        """Variações determinísticas: seeds derivadas da seed do pedido; modelos alternados entre os
        disponíveis (só os que o pedido não fixou)."""
        res = self.resources
        harm = [base.harmony_model] if "harmony_model" in fixed or not self.cfg.explore_models \
            else list(res.harmony_models)
        rhy = [base.rhythm_model] if "rhythm_model" in fixed or not self.cfg.explore_models \
            else list(res.rhythm_models)
        combos = [(h, r) for r in rhy for h in harm]
        rng = random.Random(base.seed)
        n = self.cfg.candidates_per_round * self.cfg.max_rounds
        plans = []
        for i in range(n):
            seed = base.seed if i == 0 else rng.randrange(2**31)
            h, r = combos[i % len(combos)]
            plans.append(replace(base, seed=seed, harmony_model=h, rhythm_model=r))
        return plans

    def _generate(self, idx: int, p: CompositionParams) -> Candidate:
        t = self.clock()
        c = Candidate(idx, p)
        try:
            c.gmr = compose(p)
        except (ValueError, RuntimeError, FileNotFoundError, KeyError) as exc:
            # falhas conhecidas da geração (ex.: contraponto insolúvel, checkpoint) descartam só
            # este candidato; erros de programação continuam propagando
            c.error = f"{type(exc).__name__}: {exc}"
        c.seconds = self.clock() - t
        return c

    def _repair(self, src: Candidate, idx: int) -> Candidate:
        """Transforma o candidato (reparo local) em vez de gerar outro do zero."""
        t = self.clock()
        g, rep = smooth_leaps(src.gmr, min_leap=self.cfg.repair_min_leap)
        c = Candidate(idx, src.params, gmr=g if rep["applied"] else None,
                      origin=f"repair:{src.index}", repair=rep)
        c.seconds = self.clock() - t
        return c

    def _evaluate(self, c: Candidate, prefs: dict | None) -> None:
        if c.gmr is None:
            return
        c.gmr.metrics = evaluate(c.gmr)
        bonus = preference_bonus(c.gmr, prefs, self.cfg.preference_min_n)
        c.score = score(c.gmr.metrics, self.cfg.profile, bonus, self.cfg.preference_weight)

    # ----------------------------------------------------------------- execução
    def run(self, request: str | CompositionParams, seed: int = 42, record: bool = False,
            fix: tuple[str, ...] = ()) -> BrainResult:
        self._t0 = self.clock()
        self.trace = [{"state": State.INTERPRET.value, "t": 0.0}]
        self.state = State.INTERPRET
        parsed = None
        if isinstance(request, str):
            parsed = parse(request, default_seed=seed)
            base = parsed.params
        else:
            base = request
        fixed = set(fix)  # parâmetros que o usuário fixou; explore_models=False fixa todos
        if self.resources is None:
            self.resources = detect(base.rhythm_checkpoint)
        for need, avail in (("harmony_model", self.resources.harmony_models),
                            ("rhythm_model", self.resources.rhythm_models)):
            if getattr(base, need) not in avail:
                raise ValueError(f"{need}={getattr(base, need)!r} indisponível: "
                                 f"{'; '.join(self.resources.notes) or avail}")
        plans = self._plan(base, fixed)
        self._go(State.PLAN, planned=len(plans), resources_notes=list(self.resources.notes))
        prefs = self.memory.preference_summary() if self.memory else None
        cands: list[Candidate] = []
        stop = "max_rounds"
        for rnd in range(self.cfg.max_rounds):
            batch = plans[rnd * self.cfg.candidates_per_round:(rnd + 1) * self.cfg.candidates_per_round]
            self._go(State.GENERATE, round=rnd, n=len(batch))
            new = []
            for p in batch:
                if cands and self._elapsed() > self.cfg.time_budget_s:
                    stop = "time_budget"
                    break
                new.append(self._generate(len(cands) + len(new), p))
            for c in new:
                self._evaluate(c, prefs)
            cands += new
            best = self._best(cands)
            self._go(State.EVALUATE, round=rnd, evaluated=len(new),
                     best=None if best is None else best.index,
                     best_objective=None if best is None else best.score.objective)
            if self.cfg.repair and best and best.origin == "generate" and stop != "time_budget":
                rep = self._repair(best, len(cands))
                self._go(State.REPAIR, source=best.index, changes=rep.repair["changes"])
                if rep.repair["applied"]:
                    self._evaluate(rep, prefs)
                    cands.append(rep)
                best = self._best(cands)
                self._go(State.EVALUATE, round=rnd, evaluated=int(rep.repair["applied"]),
                         best=best.index, best_objective=best.score.objective)
            if stop == "time_budget":
                break
            if best and best.score.passes_constraints and \
                    best.score.objective >= self.cfg.target_objective:
                stop = "target_reached"
                break
            if self._elapsed() > self.cfg.time_budget_s:
                stop = "time_budget"
                break
        best = self._best(cands)
        if best is None:
            raise RuntimeError("nenhum candidato válido: " + "; ".join(c.error or "" for c in cands))
        self._go(State.SELECT, chosen=best.index, total=best.score.total, stop_reason=stop)
        result = BrainResult(best, cands, self.trace, self.resources, parsed, stop)
        best.gmr.constraints["brain"] = {"version": BRAIN_VERSION, "chosen": best.index,
                                         "candidates": len(cands), "stop_reason": stop,
                                         "score": best.summary()}
        if record and self.memory is not None:
            self._go(State.RECORD)
            result.memory_id = self.memory.record_composition(best.gmr)
            self.memory.record_experiment(
                "brain_run", "Seleção por crítico entre candidatos melhora o objetivo declarado.",
                {"config": {k: v for k, v in vars(self.cfg).items() if k != "profile"},
                 "request": request if isinstance(request, str) else None},
                result.report())
        self._go(State.DONE)
        return result

    @staticmethod
    def _best(cands: list[Candidate]) -> Candidate | None:
        scored = [c for c in cands if c.score is not None]
        if not scored:
            return None
        # empate: menor índice (determinístico)
        return max(scored, key=lambda c: (*c.score.rank_key(), -c.index))
