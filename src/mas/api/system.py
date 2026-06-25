"""Fasada główna pętli systemu (Orchestrator).

Implementuje REFLECTION LOOP z specyfikacji:

    Task
      ↓
    Planner
      ↓
    Worker
      ↓
    Verifier
      ↓
    Accepted?
      ├── TAK → Learning Engine → Memory Update
      └── NIE → Feedback → Planner (nowa strategia) → Worker (ponownie)

Proces trwa do sukcesu LUB przekroczenia limitu iteracji.

Dodatkowo:
- po każdej iteracji: Verifier ocenia też Plannera (meta-weryfikacja),
- przy serii porażek Plannera: PlannerSelfImprovementMode,
- po zadaniu: Learning Engine aktualizuje wiedzę trwałą,
- całość event-driven przez Event Bus.

`MultiAgentSystem.run()` to jedyne publiczne wejście.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from mas.agents.base import AgentContext
from mas.agents.learning import LearningEngine
from mas.agents.planner import Planner
from mas.agents.verifier import Verifier
from mas.agents.worker import Worker
from mas.domain.enums import Outcome, VerificationStatus
from mas.domain.execution import (
    FailureSource,
    PlannerEvaluation,
    VerificationResult,
    WorkerResult,
)
from mas.domain.task import Task
from mas.events.bus import EventBus
from mas.events.domain_events import TaskCompleted, TaskCreated, TaskFailed
from mas.llm.client import DeterministicLLMClient, LLMClient
from mas.memory.system import MemorySystem
from mas.strategies.base import StrategyLibrary
from mas.tools.base import ToolRegistry

from .config import SystemConfig

logger = logging.getLogger(__name__)


@dataclass
class TaskOutcome:
    """Finalny wynik zadania zwracany użytkownikowi."""

    task_id: str
    success: bool
    final_result: Any
    iterations: int
    final_score: float
    outcome: Outcome
    plan_history: list[str] = field(default_factory=list)
    lesson: str = ""

    def summary(self) -> str:
        flag = "✓ SUKCES" if self.success else "✗ PORAZKA"
        return (
            f"{flag} | iter={self.iterations} score={self.final_score:.2f} "
            f"| outcome={self.outcome.value} | strategie={self.plan_history}"
        )


class MultiAgentSystem:
    """Publiczna fasada systemu wieloagentowego.

    Komponuje wszystkie zależności (DI) i udostępnia prostą metodę `run`.
    """

    def __init__(
        self,
        config: SystemConfig | None = None,
        *,
        llm: LLMClient | None = None,
        tools: ToolRegistry | None = None,
        event_bus: EventBus | None = None,
        memory: MemorySystem | None = None,
    ) -> None:
        self.config = config or SystemConfig()
        self.event_bus = event_bus or EventBus()
        self.llm = llm or DeterministicLLMClient(self.config.llm_model)
        self.memory = memory or MemorySystem(
            base_dir=self.config.memory_base_dir,
            event_bus=self.event_bus,
            top_k=self.config.retrieval_top_k,
        )
        self.tools = tools or ToolRegistry.default()
        self.strategies = StrategyLibrary()

        ctx = AgentContext(llm=self.llm, event_bus=self.event_bus, memory=self.memory)

        self.planner = Planner(ctx, self.strategies)
        self.worker = Worker(ctx, self.tools)
        self.verifier = Verifier(ctx, acceptance_score=self.config.acceptance_score)
        self.learning = LearningEngine(
            ctx,
            rule_promotion_count=self.config.rule_promotion_count,
            min_confidence_for_rule=self.config.min_confidence_for_rule,
        )

    # ------------------------------------------------------------------
    # GŁÓWNA PĘTLA
    # ------------------------------------------------------------------

    async def run(self, task: Task) -> TaskOutcome:
        """Uruchamia pełną pętlę zadania z Reflection Loop."""
        await self.event_bus.publish(TaskCreated(task_id=task.id))
        logger.info("=== START zadania %s: %s", task.id, task.description)

        working = self.memory.create_working_memory(task)

        # Stan utrzymywany między iteracjami (do finalnego learningu).
        last_result: WorkerResult = WorkerResult()
        last_verification: VerificationResult = VerificationResult(
            status=VerificationStatus.REJECTED, score=0.0, feedback="brak"
        )
        last_planner_eval: PlannerEvaluation = PlannerEvaluation(
            understanding_score=0.4,
            strategy_score=0.3,
            decomposition_score=0.5,
            memory_usage_score=0.3,
            efficiency_score=0.2,
            comments="brak oceny",
        )
        last_failure: FailureSource | None = None

        plan = await self.planner.create_plan(task, working)
        plan_history = [plan.strategy_name]

        for iteration in range(1, self.config.max_iterations + 1):
            logger.info(
                "--- Iteracja %d/%d (strategia=%s)",
                iteration,
                self.config.max_iterations,
                plan.strategy_name,
            )

            # 1) Worker wykonuje plan.
            last_result = await self.worker.execute(task, plan)

            # 2) Verifier ocenia (Worker + Planner + RCA).
            last_verification, last_planner_eval, last_failure = await self.verifier.verify(
                task, plan, last_result, iteration
            )

            if last_verification.status == VerificationStatus.ACCEPTED:
                return await self._finalize_success(
                    task, plan, last_result, last_verification, last_planner_eval, working, plan_history, iteration
                )

            # ODRZUCENIE → Reflection Loop.
            logger.info(
                "Odrzucono (score=%.2f, źródło=%s): %s",
                last_verification.score,
                last_failure.source.value if last_failure else None,
                last_verification.detected_problems,
            )

            if iteration < self.config.max_iterations:
                feedback = last_verification.feedback
                source_kind = last_failure.source.value if last_failure else None
                plan = await self.planner.revise_plan(task, working, feedback, source_kind)
                plan_history.append(plan.strategy_name)
                continue
            break

        # FINALNA PORAZKA — wykorzystujemy zapamiętane obiekty oceny.
        return await self._finalize_failure(
            task, plan, last_result, last_verification, last_planner_eval, last_failure, working, plan_history
        )

    # ------------------------------------------------------------------
    # FINALIZACJA
    # ------------------------------------------------------------------

    async def _finalize_success(
        self,
        task: Task,
        plan: Any,
        result: WorkerResult,
        verification: VerificationResult,
        planner_eval: PlannerEvaluation,
        working: Any,
        plan_history: list[str],
        iteration: int,
    ) -> TaskOutcome:
        outcome = Outcome.SUCCESS
        experience = await self.learning.learn(
            task, plan, result, verification, planner_eval, None, outcome, iteration
        )
        await self.planner.reflect(task, working, planner_eval.average(), outcome, experience.lessons_learned)
        if self.config.enable_self_improvement:
            await self.planner.maybe_self_improve(self.config.planner_failure_threshold)

        await self.event_bus.publish(
            TaskCompleted(task_id=task.id, final_score=verification.score, iterations=iteration)
        )
        self.memory.drop_working_memory(task.id)
        logger.info("=== ZAKOŃCZONO sukcesem: %s", verification.feedback)
        return TaskOutcome(
            task_id=task.id,
            success=True,
            final_result=result.result,
            iterations=iteration,
            final_score=verification.score,
            outcome=outcome,
            plan_history=plan_history,
            lesson=experience.lessons_learned,
        )

    async def _finalize_failure(
        self,
        task: Task,
        plan: Any,
        result: WorkerResult,
        verification: VerificationResult,
        planner_eval: PlannerEvaluation,
        failure: FailureSource | None,
        working: Any,
        plan_history: list[str],
    ) -> TaskOutcome:
        outcome = Outcome.FAILURE if verification.score < 0.4 else Outcome.PARTIAL
        experience = await self.learning.learn(
            task,
            plan,
            result,
            verification,
            planner_eval,
            failure,
            outcome,
            self.config.max_iterations,
        )
        await self.planner.reflect(task, working, planner_eval.average(), outcome, experience.lessons_learned)
        if self.config.enable_self_improvement:
            triggered = await self.planner.maybe_self_improve(self.config.planner_failure_threshold)
            if triggered:
                logger.warning("Uruchomiono PlannerSelfImprovementMode po porażce.")

        await self.event_bus.publish(
            TaskFailed(
                task_id=task.id,
                reason=f"Przekroczono limit iteracji ({self.config.max_iterations}).",
                iterations=self.config.max_iterations,
            )
        )
        self.memory.drop_working_memory(task.id)
        logger.info("=== ZAKOŃCZONO porażką po %d iteracjach", self.config.max_iterations)
        return TaskOutcome(
            task_id=task.id,
            success=False,
            final_result=result.result,
            iterations=self.config.max_iterations,
            final_score=verification.score,
            outcome=outcome,
            plan_history=plan_history,
            lesson=experience.lessons_learned,
        )


__all__ = ["MultiAgentSystem", "TaskOutcome"]
