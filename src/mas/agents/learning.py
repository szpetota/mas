"""Learning Engine — JEDYNY komponent modyfikujący wiedzę trwałą.

KRYTYCZNA ZASADA (z specyfikacji):
    Planner, Worker i Verifier nie mogą bezpośrednio modyfikować
    Semantic/Strategy/Failure Memory. Jedynym komponentem mającym prawo
    tworzyć nową wiedzę domeny jest Learning Engine.
    Zapobiega to zanieczyszczaniu wiedzy przez pojedyncze błędne wykonania.

Odpowiedzialności:
- po każdym zadaniu analizuje: zadanie, strategię, przebieg, oceny,
  źródła sukcesu/porażki,
- tworzy Experience,
- aktualizuje Episodic/Semantic/Strategy/Failure Memory,
- wykrywa wzorce (3 podobne sukcesy -> nowa reguła semantyczna),
- MEMORY CONSOLIDATION: Working Memory -> Knowledge Extraction -> Episodic.

Wykorzystuje metody `learning_*` MemorySystem, które są jedynym dozwolonym
kanałem zapisu wiedzy domeny.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any

from mas.agents.base import Agent, AgentContext
from mas.domain.enums import AgentRole, Outcome
from mas.domain.execution import FailureSource, PlannerEvaluation, VerificationResult, WorkerResult
from mas.domain.memory import (
    Episode,
    Experience,
    FailurePattern,
    Rule,
)
from mas.domain.task import Plan, Task, WorkingMemory
from mas.events.domain_events import LearningCompleted
from mas.memory.similarity import tokenize


class LearningEngine(Agent):
    """Silnik samodoskonalenia — jedyny "pisarz" wiedzy domeny."""

    role = AgentRole.VERIFIER  # rola logiczna; agent nie uczestniczy w pętli agentów

    def __init__(
        self,
        ctx: AgentContext,
        rule_promotion_count: int = 3,
        min_confidence_for_rule: float = 0.6,
    ) -> None:
        super().__init__(ctx)
        self.rule_promotion_count = rule_promotion_count
        self.min_confidence_for_rule = min_confidence_for_rule
        # tymczasowa pamięć kandydatów na reguły: (task_type, practice) -> list[score]
        self._rule_candidates: dict[tuple[str, str], list[float]] = defaultdict(list)

    async def learn(
        self,
        task: Task,
        plan: Plan,
        worker_result: WorkerResult,
        verification: VerificationResult,
        planner_eval: PlannerEvaluation,
        failure_source: FailureSource | None,
        outcome: Outcome,
        iterations: int,
    ) -> Experience:
        """Główna metoda: wyciąga wiedzę i aktualizuje pamięci."""
        self.logger.info(
            "Learning Engine: zadanie %s, outcome=%s, score=%.2f, iter=%d",
            task.id,
            outcome.value,
            verification.score,
            iterations,
        )

        # 1) Stwórz Experience (rekord przeglądowy).
        experience = Experience(
            task_description=task.description,
            strategy_used=plan.strategy_name,
            execution_steps=worker_result.execution_log,
            verifier_score=verification.score,
            planner_score=planner_eval.average(),
            outcome=outcome,
            lessons_learned=self._extract_lesson(task, plan, verification, planner_eval, failure_source),
            context={
                "iterations": iterations,
                "task_type": task.task_type_hint(),
                "reasoning_mode": plan.reasoning_mode.value,
                "tools_used": worker_result.tools_used,
            },
        )

        # 2) MEMORY CONSOLIDATION — zapis Episodic Memory.
        episode = Episode(
            task_type=task.task_type_hint(),
            task_description=task.description,
            strategy_used=plan.strategy_name,
            outcome=outcome,
            score=verification.score,
            lesson=experience.lessons_learned,
            task_keywords=tokenize(task.description),
        )
        await self.ctx.memory.learning_add_episode(episode)

        # 3) Aktualizacja Strategy Memory.
        await self.ctx.memory.learning_update_strategy(
            plan.strategy_name,
            success=(outcome == Outcome.SUCCESS),
            score=verification.score,
            planner_rating=planner_eval.strategy_score,
        )

        # 4) Failure Memory — tylko przy porażce.
        new_failure = False
        if outcome != Outcome.SUCCESS and failure_source is not None:
            await self.ctx.memory.learning_record_failure_pattern(
                FailurePattern(
                    task_type=task.task_type_hint(),
                    failed_strategy=plan.strategy_name,
                    root_cause=f"{failure_source.source.value}: {failure_source.explanation}",
                    lesson=experience.lessons_learned,
                )
            )
            new_failure = True

        # 5) Semantic Memory — promuj reguły po powtarzających się sukcesach.
        new_rules = await self._maybe_promote_rule(task, plan, outcome, planner_eval)

        await self._publish(
            LearningCompleted(task_id=task.id, new_rules=new_rules, updated_strategies=1)
        )
        self.logger.info(
            "Learning zakończony: rules=%d, failure_recorded=%s", new_rules, new_failure
        )
        return experience

    # ------------------------------------------------------------------
    # WYCĄGANIE WIEDZY
    # ------------------------------------------------------------------

    def _extract_lesson(
        self,
        task: Task,
        plan: Plan,
        verification: VerificationResult,
        planner_eval: PlannerEvaluation,
        failure_source: FailureSource | None,
    ) -> str:
        """Tworzy zwięzłą lekcję (jeden zdanie/zdania)."""
        if verification.status.value == "accepted":
            weakest = min(
                [
                    ("strategy", planner_eval.strategy_score),
                    ("memory", planner_eval.memory_usage_score),
                    ("efficiency", planner_eval.efficiency_score),
                ],
                key=lambda x: x[1],
            )
            return (
                f"Sukces strategii '{plan.strategy_name}' dla typu '{task.task_type_hint()}' "
                f"(score={verification.score:.2f}). Do poprawy: {weakest[0]} ({weakest[1]:.2f})."
            )
        src = failure_source.source.value if failure_source else "nieznane"
        problems = "; ".join(verification.detected_problems) or "brak szczegółów"
        return (
            f"Porażka (źródło={src}) strategii '{plan.strategy_name}' "
            f"dla typu '{task.task_type_hint()}'. Problemy: {problems}. "
            f"Unikać tej kombinacji przy podobnych zadaniach."
        )

    async def _maybe_promote_rule(
        self, task: Task, plan: Plan, outcome: Outcome, planner_eval: PlannerEvaluation
    ) -> int:
        """Promuje praktykę do Semantic Memory, gdy powtórzy się N razy.

        Heurystyka: jeśli ta sama strategia zadziałała dla tego samego typu
        zadania >= rule_promotion_count razy — tworzymy regułę.
        """
        if outcome != Outcome.SUCCESS:
            return 0
        key = (task.task_type_hint(), plan.strategy_name)
        self._rule_candidates[key].append(planner_eval.strategy_score)

        if len(self._rule_candidates[key]) >= self.rule_promotion_count:
            scores = self._rule_candidates[key]
            avg = sum(scores) / len(scores)
            if avg >= self.min_confidence_for_rule:
                rule = Rule(
                    description=(
                        f"Dla typu zadania '{key[0]}' preferuj strategię '{key[1]}' "
                        f"(historyczna skuteczność {avg:.2f})."
                    ),
                    confidence=min(1.0, avg),
                    source_task_type=key[0],
                    support_count=len(scores),
                )
                await self.ctx.memory.learning_upsert_rule(rule)
                # Resetujemy kandydata po promocji.
                self._rule_candidates[key] = []
                self.logger.info("Promowano nową regułę semantyczną: %s", rule.description)
                return 1
        return 0


__all__ = ["LearningEngine"]
