"""Planner — centralny decydent systemu.

Odpowiedzialności (zgodnie ze specyfikacją):
- analiza zadania, określenie celu,
- dekompozycja problemu,
- wybór strategii i workflow,
- wykorzystanie wiedzy historycznej (Episodic/Semantic/Strategy/Failure),
- analiza feedbacku od Verifiera,
- autorefleksja po zadaniu,
- PlannerSelfImprovementMode po serii porażek.

Planner NIE wykonuje działań — tylko zarządza procesem.

MEMORY RETRIEVAL PIPELINE (przy każdym nowym zadaniu):
    Task -> Planner -> Memory Retrieval
        -> Episodic Search -> Semantic Search -> Strategy Search -> Failure Search
        -> Plan Generation
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from mas.agents.base import Agent, AgentContext
from mas.domain.enums import AgentRole, Outcome, ReasoningMode
from mas.domain.memory import (
    FailurePattern,
    PlanReflection,
    PlannerDecision,
    PlannerExperience,
)
from mas.domain.task import Plan, PlanStep, Task, WorkingMemory
from mas.events.domain_events import (
    PlanGenerated,
    PlanRevised,
    PlannerSelfImprovement,
)
from mas.strategies.base import Strategy, StrategyLibrary


@dataclass
class RetrievalResult:
    """Wynik retrievalu pamięci dla zadania (do logowania i do planu)."""

    episodes: list = field(default_factory=list)
    rules: list = field(default_factory=list)
    strategies: list = field(default_factory=list)
    failures: list = field(default_factory=list)

    def summary(self) -> dict[str, int]:
        return {
            "episodes": len(self.episodes),
            "rules": len(self.rules),
            "strategies": len(self.strategies),
            "failures": len(self.failures),
        }


class Planner(Agent):
    """Centralny decydent. Planuje, nie wykonuje."""

    role = AgentRole.PLANNER

    def __init__(self, ctx: AgentContext, strategies: StrategyLibrary | None = None) -> None:
        super().__init__(ctx)
        self.strategies = strategies or StrategyLibrary()
        self._failure_streak = 0  # liczba kolejnych porażek z winy Plannera

    # ------------------------------------------------------------------
    # GŁÓWNE WEJŚCIA
    # ------------------------------------------------------------------

    async def create_plan(self, task: Task, working: WorkingMemory) -> Plan:
        """Tworzy pierwszy plan dla zadania (z pełnym retrievalem pamięci)."""
        self.logger.info("Tworzenie planu dla zadania %s (typ=%s)", task.id, task.task_type_hint())

        retrieval = self._retrieve(task)
        strategy = self._select_strategy(task, retrieval)
        steps = self._decompose(task, strategy, retrieval)
        rationale = self._build_rationale(task, strategy, retrieval)

        plan = Plan(
            task_id=task.id,
            strategy_name=strategy.name,
            reasoning_mode=strategy.reasoning_mode,
            steps=steps,
            rationale=rationale,
            confidence=self._estimate_confidence(strategy, retrieval),
            memory_context={
                "retrieval": retrieval.summary(),
                "relevant_rules": [r.description for r in retrieval.rules[:3]],
                "similar_episodes": [e.task_description for e in retrieval.episodes[:3]],
                "failure_warnings": [f.lesson for f in retrieval.failures[:3]],
            },
            iteration=working.iteration_count + 1,
        )
        working.record_iteration(plan)

        # Zapis decyzji Plannera (metadane, NIE wiedza domeny).
        await self.ctx.memory.record_planner_decision(
            PlannerDecision(
                task_id=task.id,
                chosen_strategy=strategy.name,
                rationale=rationale,
                confidence=plan.confidence,
            )
        )
        await self._publish(
            PlanGenerated(
                task_id=task.id,
                strategy_name=strategy.name,
                iteration=plan.iteration,
                confidence=plan.confidence,
            )
        )
        return plan

    async def revise_plan(
        self, task: Task, working: WorkingMemory, feedback: str, failure_source_kind: str | None
    ) -> Plan:
        """Wchodzi w Reflection Loop: nowa strategia na podstawie feedbacku."""
        self.logger.info("Rewizja planu (iteracja %d) — feedback: %s", working.iteration_count + 1, feedback[:120])

        # Jeśli błąd leżał po stronie Plannera — zwiększamy licznik porażek.
        if failure_source_kind == "planner":
            self._failure_streak += 1
        else:
            # Porażka nie z winy Plannera nie łamie jego passy.
            self._failure_streak = max(0, self._failure_streak)

        retrieval = self._retrieve(task)
        # W re-retry Preferujemy strategie, których jeszcze nie próbowaliśmy.
        tried = {p.strategy_name for p in working.plan_history}
        new_strategy = self._select_alternative_strategy(task, retrieval, tried, feedback)

        steps = self._decompose(task, new_strategy, retrieval)
        rationale = f"[Rewizja] {feedback[:160]} → przejście na strategię '{new_strategy.name}'."

        plan = Plan(
            task_id=task.id,
            strategy_name=new_strategy.name,
            reasoning_mode=new_strategy.reasoning_mode,
            steps=steps,
            rationale=rationale,
            confidence=max(0.2, new_strategy.recommended_steps and 0.55 or 0.5),
            memory_context={
                "retrieval": retrieval.summary(),
                "previous_failure": feedback,
                "tried_strategies": sorted(tried),
            },
            iteration=working.iteration_count + 1,
        )
        working.record_iteration(plan)
        working.push_feedback(feedback)

        await self.ctx.memory.record_planner_decision(
            PlannerDecision(
                task_id=task.id,
                chosen_strategy=new_strategy.name,
                rationale=rationale,
                confidence=plan.confidence,
            )
        )
        await self._publish(
            PlanRevised(task_id=task.id, new_strategy=new_strategy.name, iteration=plan.iteration)
        )
        return plan

    # ------------------------------------------------------------------
    # PLAN REFLECTION (po zakończeniu zadania)
    # ------------------------------------------------------------------

    async def reflect(
        self, task: Task, working: WorkingMemory, planner_score: float, outcome: Outcome, lesson: str
    ) -> PlanReflection:
        """Autorefleksja Plannera — co zadziałało, co nie."""
        strategies_tried = [p.strategy_name for p in working.plan_history]
        worked = []
        failed = []
        if outcome == Outcome.SUCCESS:
            worked.append(f"Strategia '{strategies_tried[-1]}' doprowadziła do sukcesu.")
        else:
            failed.extend(f"Strategia '{s}' nie przyniosła sukcesu." for s in strategies_tried)

        alt = [s.name for s in self.strategies.all() if s.name not in strategies_tried][:3]
        confidence_adj = 0.05 if outcome == Outcome.SUCCESS else -0.05

        reflection = PlanReflection(
            task_id=task.id,
            what_worked=worked,
            what_failed=failed,
            alternative_strategies=alt,
            confidence_adjustment=confidence_adj,
        )
        await self.ctx.memory.record_plan_reflection(reflection)
        await self.ctx.memory.record_planner_experience(
            PlannerExperience(
                task_type=task.task_type_hint(),
                selected_strategy=strategies_tried[-1] if strategies_tried else "n/a",
                planner_score=planner_score,
                outcome=outcome,
                lessons_learned=lesson,
            )
        )
        # Reset passy przy finalnym outcome.
        if outcome == Outcome.SUCCESS:
            self._failure_streak = 0
        return reflection

    # ------------------------------------------------------------------
    # PLANNER SELF-IMPROVEMENT MODE
    # ------------------------------------------------------------------

    async def maybe_self_improve(self, threshold: int) -> bool:
        """Uruchamia Self-Improvement, gdy _failure_streak > threshold.

        Zwraca True, jeśli tryb został uruchomiony.
        """
        if self._failure_streak <= threshold:
            return False

        self.logger.warning(
            "PlannerSelfImprovementMode: %d kolejnych porażek z winy Plannera (próg=%d)",
            self._failure_streak,
            threshold,
        )
        patterns = await self._detect_error_patterns()
        await self._publish(
            PlannerSelfImprovement(task_id=None, detected_patterns=patterns)
        )
        # Po analizie resetujemy licznik — heurystyki zostały wygenerowane.
        self._failure_streak = 0
        return True

    async def _detect_error_patterns(self) -> list[str]:
        """Wykrywa powtarzające się wzorce w decyzjach Plannera."""
        experiences = self.ctx.memory.planner_experiences(limit=20)
        if not experiences:
            return []
        # Grupujemy strategie z niskim score.
        weak: dict[str, int] = {}
        for e in experiences:
            if e.planner_score < 0.5:
                weak[e.selected_strategy] = weak.get(e.selected_strategy, 0) + 1
        patterns = [f"Strategia '{k}' słaba w {v} przypadkach (score<0.5)" for k, v in weak.items() if v >= 2]
        self.logger.info("Wykryte wzorce błędów Plannera: %s", patterns)
        return patterns

    # ------------------------------------------------------------------
    # MEMORY RETRIEVAL PIPELINE
    # ------------------------------------------------------------------

    def _retrieve(self, task: Task) -> RetrievalResult:
        """Przeszukuje wszystkie 4 długoterminowe pamięci przed planowaniem."""
        query = task.description
        return RetrievalResult(
            episodes=self.ctx.memory.search_episodic(query),
            rules=self.ctx.memory.relevant_rules(query),
            strategies=self.ctx.memory.strategy_ranking(),
            failures=self.ctx.memory.relevant_failures(query),
        )

    # ------------------------------------------------------------------
    # STRATEGY SELECTION (z preferencją historii sukcesów)
    # ------------------------------------------------------------------

    def _select_strategy(self, task: Task, retrieval: RetrievalResult) -> Strategy:
        """Wybiera strategię, preferując te o najwyższej skuteczności historycznej."""
        task_type = task.task_type_hint()
        # 1) Czy mamy epizod z tego samego typu z wysokim score?
        best_episode = max(
            (e for e in retrieval.episodes if e.task_type == task_type),
            key=lambda e: e.score,
            default=None,
        )
        if best_episode and best_episode.score >= 0.7:
            strat = self.strategies.get(best_episode.strategy_used)
            if strat:
                self.logger.info("Wybrano strategię z epizodu: %s (score=%.2f)", strat.name, best_episode.score)
                return strat

        # 2) Czy w strategii rankingowej jest wyraźny lider?
        if retrieval.strategies:
            top = retrieval.strategies[0]
            if top.total_uses >= 2 and top.success_rate() >= 0.6:
                strat = self.strategies.get(top.strategy_name)
                if strat:
                    return strat

        # 3) Heurystyka domyślna wg typu zadania.
        return self._default_strategy_for_type(task_type)

    def _select_alternative_strategy(
        self, task: Task, retrieval: RetrievalResult, tried: set[str], feedback: str
    ) -> Strategy:
        """Wybiera strategię inną niż dotychczas próbowane."""
        candidates = [s for s in self.strategies.all() if s.name not in tried]
        if not candidates:
            candidates = self.strategies.all()
        # Preferuj strategie z dobrem rankingiem, których nie próbowaliśmy.
        ranked_names = {s.strategy_name: i for i, s in enumerate(retrieval.strategies)}
        candidates.sort(key=lambda s: ranked_names.get(s.name, 999))
        return candidates[0]

    def _default_strategy_for_type(self, task_type: str) -> Strategy:
        defaults = {
            "code": "decompose_and_solve",
            "data": "decompose_and_solve",
            "math": "direct_execution",
            "text": "direct_execution",
            "general": "decompose_and_solve",
        }
        name = defaults.get(task_type, "decompose_and_solve")
        return self.strategies.get(name) or self.strategies.get("direct_execution")  # type: ignore[return-value]

    # ------------------------------------------------------------------
    # DEKOMPOZYCJA
    # ------------------------------------------------------------------

    def _decompose(self, task: Task, strategy: Strategy, retrieval: RetrievalResult) -> list[PlanStep]:
        """Tworzy kroki planu wg zalecanej liczby dla strategii."""
        n = max(1, strategy.recommended_steps)
        steps: list[PlanStep] = []
        if n == 1:
            steps.append(
                PlanStep(
                    order=1,
                    description=f"Wykonaj: {task.description}",
                    tool_hints=strategy.preferred_tools,
                    expected_output="rezultat zgodny z wymaganiami",
                )
            )
            return steps

        # Wieloetapowy szkielet dekompozycji.
        skeleton = self._decomposition_skeleton(task, n)
        for i, desc in enumerate(skeleton, start=1):
            steps.append(
                PlanStep(
                    order=i,
                    description=desc,
                    tool_hints=strategy.preferred_tools if i == n else [],
                    expected_output="pośredni artefakt" if i < n else "rezultat końcowy",
                )
            )
        return steps

    def _decomposition_skeleton(self, task: Task, n: int) -> list[str]:
        """Zwraca n opisów kroków (heurystyka — w produkcji LLM)."""
        if n <= 1:
            return [f"Wykonaj: {task.description}"]
        base = [
            f"Zanalizuj wymagania: {task.description[:120]}",
            "Zbierz i waliduj dane wejściowe / założenia",
            f"Zrealizuj główne zadanie ({task.task_type_hint()})",
            "Weryfikuj wynik względem wymagań i napraw defekty",
        ][:n]
        # Dopełnienie, gdy n > 4.
        while len(base) < n:
            base.append(f"Etap uzupełniający {len(base) + 1}")
        return base

    # ------------------------------------------------------------------
    # POMOCNICZE
    # ------------------------------------------------------------------

    def _build_rationale(self, task: Task, strategy: Strategy, retrieval: RetrievalResult) -> str:
        parts = [f"Wybrano '{strategy.name}' — {strategy.description}"]
        if retrieval.episodes:
            parts.append(f"Opieram się na {len(retrieval.episodes)} podobnych epizodach.")
        if retrieval.failures:
            parts.append(f"Unikam {len(retrieval.failures)} znanych wzorców błędów.")
        if retrieval.rules:
            parts.append(f"Stosuję {len(retrieval.rules)} reguł semantycznych.")
        return " ".join(parts)

    def _estimate_confidence(self, strategy: Strategy, retrieval: RetrievalResult) -> float:
        base = 0.5
        if retrieval.episodes:
            avg_score = sum(e.score for e in retrieval.episodes) / len(retrieval.episodes)
            base = 0.4 + 0.4 * avg_score
        # Kary za braki wiedzy.
        if not retrieval.rules:
            base -= 0.05
        if retrieval.failures and not retrieval.episodes:
            base -= 0.05
        return max(0.1, min(0.95, base))


__all__ = ["Planner", "RetrievalResult"]
