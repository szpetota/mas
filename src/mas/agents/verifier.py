"""Verifier — kontrola jakości (Workera i Plannera) + Root Cause Analysis.

Odpowiedzialności (zgodnie ze specyfikacją):

1. WERYFIKACJA WORKERA:
   - zgodność z celem, kompletność, poprawność logiczna/techniczna,
   - jakość rozwiązania, zgodność z wymaganiami.
   Zwraca VerificationResult(status, score, feedback, detected_problems).

2. META WERYFIKACJA PLANNERA:
   - zrozumienie problemu, wybór strategii, podział zadania,
   - wykorzystanie pamięci, efektywność procesu, liczba iteracji.
   Zwraca PlannerEvaluation(understanding/strategy/decomposition/
   memory_usage/efficiency_score, comments).

3. ROOT CAUSE ANALYSIS (gdy odrzucono):
   Zwraca FailureSource(source=planner|worker|memory|tool|mixed,
   confidence, explanation).

VERIFIER MEMORY BEHAVIOUR:
- Odczyt: wymagania, plan, wynik Workera, wcześniejsze podobne przypadki.
- Zapis: VerificationRecord (metadane oceny — NIE wiedza domeny).
"""
from __future__ import annotations

from typing import Any

from mas.agents.base import Agent, AgentContext
from mas.domain.enums import AgentRole, FailureSourceKind, VerificationStatus
from mas.domain.execution import (
    FailureSource,
    PlannerEvaluation,
    VerificationRecord,
    VerificationResult,
    WorkerResult,
)
from mas.domain.task import Plan, Task
from mas.events.domain_events import (
    VerifierAccepted,
    VerifierEvaluation,
    VerifierRejected,
)


# Wagi kryteriów weryfikacji Workera.
_WORKER_CRITERIA = {
    "goal_alignment": 0.30,
    "completeness": 0.20,
    "logical_correctness": 0.20,
    "technical_correctness": 0.15,
    "quality": 0.10,
    "requirements_match": 0.05,
}


class Verifier(Agent):
    """Agent kontrolujący jakość. Nie ocenia tylko wyniku — też decyzji Plannera."""

    role = AgentRole.VERIFIER

    def __init__(self, ctx: AgentContext, acceptance_score: float = 0.75) -> None:
        super().__init__(ctx)
        self.acceptance_score = acceptance_score

    # ------------------------------------------------------------------
    # GŁÓWNE WEJŚCIE — pełna weryfikacja (Worker + Planner + RCA)
    # ------------------------------------------------------------------

    async def verify(
        self, task: Task, plan: Plan, worker_result: WorkerResult, iteration: int
    ) -> tuple[VerificationResult, PlannerEvaluation, FailureSource | None]:
        """Kompletna ocena: Worker + Planner + (opcjonalnie) Root Cause."""
        self.logger.info("Weryfikacja zadania %s (iteracja %d)", task.id, iteration)

        v_result = self._evaluate_worker(task, plan, worker_result)
        p_eval = self._evaluate_planner(task, plan, iteration, v_result)

        failure_source = None
        accepted = v_result.status == VerificationStatus.ACCEPTED

        if not accepted:
            failure_source = self._root_cause(task, plan, worker_result, v_result, p_eval)
            await self._publish(
                VerifierRejected(
                    task_id=task.id, score=v_result.score, failure_source=failure_source.source.value
                )
            )
        else:
            await self._publish(VerifierAccepted(task_id=task.id, score=v_result.score))

        await self._publish(VerifierEvaluation(task_id=task.id, score=v_result.score, status=v_result.status.value))

        # Zapis rekordu weryfikacji (metadane — NIE wiedza domeny).
        await self.ctx.memory.record_verification(
            VerificationRecord(
                task_id=task.id,
                score=v_result.score,
                planner_score=p_eval.average(),
                failure_source=failure_source.source if failure_source else None,
                comments=f"{v_result.feedback} || {p_eval.comments}",
            )
        )
        return v_result, p_eval, failure_source

    # ------------------------------------------------------------------
    # WERYFIKACJA WORKERA
    # ------------------------------------------------------------------

    def _evaluate_worker(self, task: Task, plan: Plan, wr: WorkerResult) -> VerificationResult:
        """Ocenia rezultat Workera wg 6 kryteriów (wagi w _WORKER_CRITERIA)."""
        scores: dict[str, float] = {}
        problems: list[str] = []

        # 1) goal_alignment — czy wynik w ogóle powstał.
        has_result = wr.result is not None
        scores["goal_alignment"] = 1.0 if has_result else 0.0
        if not has_result:
            problems.append("Brak rezultatu.")

        # 2) completeness — czy wszystkie kroki planu się wykonały.
        executed = sum(1 for line in wr.execution_log if "zakończony" in line.lower())
        total = max(1, len(plan.steps))
        scores["completeness"] = min(1.0, executed / total)
        if executed < total:
            problems.append(f"Wykonano {executed}/{total} kroków planu.")

        # 3) logical_correctness — czy wynik ma sens (heurystycznie).
        scores["logical_correctness"] = self._score_logical(wr.result)
        if scores["logical_correctness"] < 0.5:
            problems.append("Wątpliwa poprawność logiczna wyniku.")

        # 4) technical_correctness — czy narzędzia zadziałały / czy był błąd.
        has_error = any("błąd" in line.lower() or "error" in line.lower() for line in wr.execution_log)
        scores["technical_correctness"] = 0.3 if has_error else 1.0
        if has_error:
            problems.append("Wykryto błędy techniczne w logu wykonania.")

        # 5) quality — złożoność / bogatość rezultatu.
        scores["quality"] = self._score_quality(wr.result, wr.reasoning)
        # 6) requirements_match — pokrycie wymagań w wyniku.
        scores["requirements_match"] = self._score_requirements(task, wr.result)

        score = sum(_WORKER_CRITERIA[k] * scores[k] for k in _WORKER_CRITERIA)
        status = VerificationStatus.ACCEPTED if score >= self.acceptance_score else VerificationStatus.REJECTED
        feedback = self._compose_feedback(scores, status)

        return VerificationResult(
            status=status,
            score=round(score, 3),
            feedback=feedback,
            detected_problems=problems,
        )

    def _score_logical(self, result: Any) -> float:
        """Heurystyczna poprawność logiczna."""
        if result is None:
            return 0.0
        if isinstance(result, dict):
            # dict z "result" lub "error" — sensowny jeśli ma result bez error.
            if result.get("error"):
                return 0.2
            return 1.0 if "result" in result else 0.6
        return 0.8

    def _score_quality(self, result: Any, reasoning: str) -> float:
        if result is None:
            return 0.0
        score = 0.5
        if isinstance(result, (dict, list)) and len(str(result)) > 20:
            score += 0.3
        if reasoning:
            score += 0.2
        return min(1.0, score)

    def _score_requirements(self, task: Task, result: Any) -> float:
        if not task.requirements:
            return 1.0
        blob = str(result).lower()
        hits = sum(1 for r in task.requirements if r.lower() in blob)
        return hits / len(task.requirements)

    def _compose_feedback(self, scores: dict[str, float], status: VerificationStatus) -> str:
        weakest = min(scores, key=scores.get)  # type: ignore[arg-type]
        emoji = "OK" if status == VerificationStatus.ACCEPTED else "REJECT"
        return f"[{emoji}] score słabego kryterium '{weakest}'={scores[weakest]:.2f}."

    # ------------------------------------------------------------------
    # META WERYFIKACJA PLANNERA
    # ------------------------------------------------------------------

    def _evaluate_planner(
        self, task: Task, plan: Plan, iteration: int, v_result: VerificationResult
    ) -> PlannerEvaluation:
        """Ocenia jakość DECYZJI Plannera (nie wynik Workera)."""
        # understanding — czy dekompozycja pasuje do opisu zadania.
        understanding = self._score_understanding(task, plan)
        # strategy — czy wybrana strategia historycznie się sprawdzała.
        strategy = self._score_strategy(plan)
        # decomposition — czy liczba kroków jest sensowna.
        decomposition = self._score_decomposition(task, plan)
        # memory_usage — czy Planner wykorzystał wiedzę (memory_context).
        memory_usage = self._score_memory_usage(plan)
        # efficiency — odwrotnie proporcjonalne do liczby iteracji.
        efficiency = max(0.1, 1.0 - 0.25 * (iteration - 1))

        comments = self._planner_comments(understanding, strategy, decomposition, memory_usage, plan)
        return PlannerEvaluation(
            understanding_score=round(understanding, 3),
            strategy_score=round(strategy, 3),
            decomposition_score=round(decomposition, 3),
            memory_usage_score=round(memory_usage, 3),
            efficiency_score=round(efficiency, 3),
            comments=comments,
        )

    def _score_understanding(self, task: Task, plan: Plan) -> float:
        if not plan.steps:
            return 0.2
        # Czy opisy kroków nawiązują do zadania (wspólne słowa)?
        from mas.memory.similarity import score as sim
        plan_text = " ".join(s.description for s in plan.steps)
        return max(0.3, sim(task.description, plan_text))

    def _score_strategy(self, plan: Plan) -> float:
        stats = self.ctx.memory.strategy_by_name(plan.strategy_name)
        if stats is None:
            return 0.4  # brak danych — neutralnie.
        if stats.total_uses == 0:
            return 0.5
        return 0.5 * stats.success_rate() + 0.5 * stats.average_score

    def _score_decomposition(self, task: Task, plan: Plan) -> float:
        n = len(plan.steps)
        if n == 0:
            return 0.1
        # Idealnie 1–4 kroki.
        if 1 <= n <= 4:
            return 1.0
        if n <= 6:
            return 0.7
        return 0.4

    def _score_memory_usage(self, plan: Plan) -> float:
        retrieval = (plan.memory_context or {}).get("retrieval", {})
        total = sum(retrieval.values()) if isinstance(retrieval, dict) else 0
        if total == 0:
            return 0.1
        if total >= 8:
            return 1.0
        return min(1.0, 0.2 + 0.1 * total)

    def _planner_comments(
        self, understanding: float, strategy: float, decomposition: float, memory: float, plan: Plan
    ) -> str:
        weak = []
        if strategy < 0.4:
            weak.append("strategia słaba historycznie")
        if memory < 0.3:
            weak.append("słabe wykorzystanie pamięci")
        if decomposition < 0.5:
            weak.append("dekompozycja nieoptymalna")
        if understanding < 0.4:
            weak.append("słabe zrozumienie problemu")
        if not weak:
            return f"Dobra decyzja Plannera (strategia={plan.strategy_name})."
        return "Planner: " + ", ".join(weak) + "."

    # ------------------------------------------------------------------
    # ROOT CAUSE ANALYSIS
    # ------------------------------------------------------------------

    def _root_cause(
        self,
        task: Task,
        plan: Plan,
        wr: WorkerResult,
        v_result: VerificationResult,
        p_eval: PlannerEvaluation,
    ) -> FailureSource:
        """Diagnozuje źródło błędu: planner | worker | memory | tool | mixed."""
        planner_weak = p_eval.average() < 0.5
        worker_failed = v_result.score < 0.4
        tool_error = any("błąd" in l.lower() and "narzędzi" in l.lower() for l in wr.execution_log) or any(
            "error" in str(t).lower() for t in (wr.tools_used or [])
        )
        memory_gap = p_eval.memory_usage_score < 0.3

        causes: list[tuple[FailureSourceKind, float]] = []
        if planner_weak:
            causes.append((FailureSourceKind.PLANNER, 0.7))
        if worker_failed:
            causes.append((FailureSourceKind.WORKER, 0.7))
        if memory_gap and not planner_weak:
            causes.append((FailureSourceKind.MEMORY, 0.6))
        if tool_error:
            causes.append((FailureSourceKind.TOOL, 0.6))

        if not causes:
            causes.append((FailureSourceKind.WORKER, 0.5))
        if len(causes) >= 2:
            # Wiele źródeł — dominujące, ale oznaczamy jako mixed.
            primary = max(causes, key=lambda c: c[1])
            explanation = (
                f"Wykryto wiele źródeł: {[c[0].value for c in causes]}. "
                f"Dominujące: {primary[0].value}. Problemy: {v_result.detected_problems}."
            )
            return FailureSource(source=FailureSourceKind.MIXED, confidence=primary[1], explanation=explanation)

        kind, conf = causes[0]
        return FailureSource(
            source=kind,
            confidence=conf,
            explanation=f"{kind.value}: {v_result.feedback} Problemy: {v_result.detected_problems}.",
        )


__all__ = ["Verifier"]
