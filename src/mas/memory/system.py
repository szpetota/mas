"""System pamięci wieloagentowej.

Implementuje 5 typów pamięci opisanych w specyfikacji:

    Working Memory   — krótkoterminowa (per zadanie, w RAM)
    Episodic Memory  — konkretne doświadczenia
    Semantic Memory  — trwałe reguły (tworzone TYLKO przez Learning Engine)
    Strategy Memory  — statystyki skuteczności strategii
    Failure Memory   — wzorce błędów

MEMORY ACCESS PROTOCOL (krytyczna zasada):

    Planner / Worker / Verifier NIE mogą bezpośrednio modyfikować
    Semantic/Strategy/Failure Memory. Jedynym komponentem mającym prawo
    tworzyć trwałą wiedzę domeny jest Learning Engine.

    Implementujemy to przez wyraźny podział metod:
      - metody READ (publiczne, dla każdego agenta),
      - metody WRITE z prefiksem `learning_*` (używane przez Learning Engine),
      - metody pomocnicze dla Plannera/Workera/Verifiera zapisujące
        wyłącznie ich własne metadane (decisions, traces, verification records),
        które nie są wiedzą domeny.
"""
from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Iterable

from mas.domain.base import utcnow
from mas.domain.enums import FailureSourceKind, Outcome
from mas.domain.execution import (
    ExecutionTrace,
    FailureSource,
    PlannerEvaluation,
    VerificationRecord,
)
from mas.domain.memory import (
    Episode,
    FailurePattern,
    PlanReflection,
    PlannerDecision,
    PlannerExperience,
    Rule,
    StrategyStats,
)
from mas.domain.task import Task, WorkingMemory
from mas.events.bus import EventBus
from mas.events.domain_events import MemoryUpdated
from mas.storage.store import JsonlStore

from .similarity import score as text_score
from .similarity import tokenize

logger = logging.getLogger(__name__)


class MemorySystem:
    """Agreguje wszystkie magazyny pamięci i wymusza protokół dostępu."""

    def __init__(self, base_dir: str | Path, event_bus: EventBus, top_k: int = 5) -> None:
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.event_bus = event_bus
        self.top_k = top_k

        # Długoterminowe magazyny persystentne.
        self._episodic: JsonlStore[Episode] = JsonlStore(self.base_dir / "episodic.jsonl", Episode)
        self._semantic: JsonlStore[Rule] = JsonlStore(self.base_dir / "semantic.jsonl", Rule)
        self._strategy: JsonlStore[StrategyStats] = JsonlStore(self.base_dir / "strategy.jsonl", StrategyStats)
        self._failure: JsonlStore[FailurePattern] = JsonlStore(self.base_dir / "failure.jsonl", FailurePattern)

        # Magazyny metadanych (nie-wiedza-domeny).
        self._planner_decisions: JsonlStore[PlannerDecision] = JsonlStore(
            self.base_dir / "planner_decisions.jsonl", PlannerDecision
        )
        self._planner_experiences: JsonlStore[PlannerExperience] = JsonlStore(
            self.base_dir / "planner_experiences.jsonl", PlannerExperience
        )
        self._plan_reflections: JsonlStore[PlanReflection] = JsonlStore(
            self.base_dir / "plan_reflections.jsonl", PlanReflection
        )
        self._execution_traces: JsonlStore[ExecutionTrace] = JsonlStore(
            self.base_dir / "execution_traces.jsonl", ExecutionTrace
        )
        self._verification_records: JsonlStore[VerificationRecord] = JsonlStore(
            self.base_dir / "verification_records.jsonl", VerificationRecord
        )

        # Pamięć robocza — wyłącznie w RAM.
        self._working: dict[str, WorkingMemory] = {}

        # Cache w pamięci dla szybkiego retrievalu.
        self._episodic_cache: list[Episode] = self._episodic.load_all()
        self._semantic_cache: list[Rule] = self._semantic.load_all()
        self._strategy_cache: list[StrategyStats] = self._strategy.load_all()
        self._failure_cache: list[FailurePattern] = self._failure.load_all()

        logger.info(
            "MemorySystem gotowy: %d epizodów, %d reguł, %d strategii, %d wzorców błędów",
            len(self._episodic_cache),
            len(self._semantic_cache),
            len(self._strategy_cache),
            len(self._failure_cache),
        )

    # ------------------------------------------------------------------
    # WORKING MEMORY (per zadanie, RAM)
    # ------------------------------------------------------------------

    def create_working_memory(self, task: Task) -> WorkingMemory:
        wm = WorkingMemory(task_id=task.id)
        self._working[task.id] = wm
        return wm

    def get_working_memory(self, task_id: str) -> WorkingMemory | None:
        return self._working.get(task_id)

    def drop_working_memory(self, task_id: str) -> None:
        self._working.pop(task_id, None)

    # ------------------------------------------------------------------
    # READ — EPISODIC (dla każdego agenta)
    # ------------------------------------------------------------------

    def search_episodic(self, query: str, top_k: int | None = None) -> list[Episode]:
        """Zwraca najbardziej podobne epizody do zapytania."""
        k = top_k or self.top_k
        scored = [(e, max(text_score(query, e.task_description), text_score(query, e.lesson))) for e in self._episodic_cache]
        scored.sort(key=lambda x: x[1], reverse=True)
        return [e for e, s in scored[:k] if s > 0.0]

    def episodic_for_task_type(self, task_type: str, limit: int = 10) -> list[Episode]:
        return [e for e in self._episodic_cache if e.task_type == task_type][:limit]

    # ------------------------------------------------------------------
    # READ — SEMANTIC
    # ------------------------------------------------------------------

    def relevant_rules(self, query: str, top_k: int = 5) -> list[Rule]:
        scored = [(r, text_score(query, r.description)) for r in self._semantic_cache]
        scored.sort(key=lambda x: (x[1] * (0.5 + 0.5 * x[0].confidence)), reverse=True)
        return [r for r, _ in scored[:top_k]]

    def all_rules(self) -> list[Rule]:
        return list(self._semantic_cache)

    # ------------------------------------------------------------------
    # READ — STRATEGY
    # ------------------------------------------------------------------

    def strategy_ranking(self) -> list[StrategyStats]:
        """Strategie posortowane malejąco wg skuteczności historycznej."""
        return sorted(self._strategy_cache, key=lambda s: (s.success_rate(), s.average_score), reverse=True)

    def strategy_by_name(self, name: str) -> StrategyStats | None:
        return next((s for s in self._strategy_cache if s.strategy_name == name), None)

    # ------------------------------------------------------------------
    # READ — FAILURE
    # ------------------------------------------------------------------

    def relevant_failures(self, query: str, top_k: int = 5) -> list[FailurePattern]:
        scored = [
            (f, max(text_score(query, f.root_cause), text_score(query, f.lesson), text_score(query, f.task_type)))
            for f in self._failure_cache
        ]
        scored.sort(key=lambda x: x[1], reverse=True)
        return [f for f, _ in scored[:top_k]]

    # ==================================================================
    # WRITE — TYLKO DLA LEARNING ENGINE (wiedza trwała domeny)
    # ==================================================================

    async def learning_add_episode(self, episode: Episode) -> None:
        self._episodic_cache.append(episode)
        await self._episodic.append(episode)
        await self._emit("episodic")

    async def learning_upsert_rule(self, rule: Rule) -> None:
        """Dodaje nową regułę LUB wzmacnia istniejącą o tym samym opisie."""
        existing = next((r for r in self._semantic_cache if r.description == rule.description), None)
        if existing is None:
            self._semantic_cache.append(rule)
        else:
            existing.description = rule.description
            existing.confidence = max(existing.confidence, rule.confidence)
            existing.support_count += rule.support_count
            existing.source_task_type = rule.source_task_type or existing.source_task_type
        await self._semantic.rewrite(self._semantic_cache)
        await self._emit("semantic")

    async def learning_update_strategy(
        self, name: str, *, success: bool, score: float, planner_rating: float | None = None
    ) -> StrategyStats:
        """Aktualizuje (lub tworzy) statystyki strategii."""
        stats = self.strategy_by_name(name)
        if stats is None:
            stats = StrategyStats(strategy_name=name, planner_rating=planner_rating or 0.5)
            self._strategy_cache.append(stats)
        stats.total_uses += 1
        if success:
            stats.success_count += 1
        else:
            stats.failure_count += 1
        # Wykładnicza średnia krocząca — ostatnie wyniki ważą bardziej.
        stats.average_score = 0.7 * stats.average_score + 0.3 * score
        if planner_rating is not None:
            stats.planner_rating = 0.7 * stats.planner_rating + 0.3 * planner_rating
        stats.last_used = utcnow()
        await self._strategy.rewrite(self._strategy_cache)
        await self._emit("strategy")
        return stats

    async def learning_record_failure_pattern(self, pattern: FailurePattern) -> None:
        existing = next(
            (
                f
                for f in self._failure_cache
                if f.task_type == pattern.task_type and f.failed_strategy == pattern.failed_strategy
            ),
            None,
        )
        if existing is None:
            self._failure_cache.append(pattern)
        else:
            existing.occurrences += 1
            existing.root_cause = pattern.root_cause or existing.root_cause
            existing.lesson = pattern.lesson or existing.lesson
        await self._failure.rewrite(self._failure_cache)
        await self._emit("failure")

    # ==================================================================
    # WRITE — METADANE AGENTÓW (nie-wiedza-domeny)
    # ==================================================================

    async def record_planner_decision(self, decision: PlannerDecision) -> None:
        await self._planner_decisions.append(decision)

    async def record_planner_experience(self, exp: PlannerExperience) -> None:
        await self._planner_experiences.append(exp)

    async def record_plan_reflection(self, reflection: PlanReflection) -> None:
        await self._plan_reflections.append(reflection)

    async def record_execution_trace(self, trace: ExecutionTrace) -> None:
        await self._execution_traces.append(trace)

    async def record_verification(self, record: VerificationRecord) -> None:
        await self._verification_records.append(record)

    # ------------------------------------------------------------------
    # READ — METADANE (głównie dla Self-Improvement)
    # ------------------------------------------------------------------

    def planner_experiences(self, limit: int = 50) -> list[PlannerExperience]:
        return self._planner_experiences.load_all()[-limit:]

    def planner_decisions(self, limit: int = 50) -> list[PlannerDecision]:
        return self._planner_decisions.load_all()[-limit:]

    # ------------------------------------------------------------------
    # POMOCNICZE
    # ------------------------------------------------------------------

    async def _emit(self, store: str) -> None:
        await self.event_bus.publish(MemoryUpdated(store=store))

    def stats(self) -> dict[str, int]:
        return {
            "episodic": len(self._episodic_cache),
            "semantic": len(self._semantic_cache),
            "strategy": len(self._strategy_cache),
            "failure": len(self._failure_cache),
            "working": len(self._working),
        }


__all__ = ["MemorySystem"]
