"""Modele pamięci długoterminowej.

Sekcje specyfikacji:
- Episodic Memory → Episode,
- Semantic Memory → Rule,
- Strategy Memory → StrategyStats,
- Failure Memory → FailurePattern,
- Rekordy decyzyjne Plannera: PlannerDecision, PlannerExperience, PlanReflection.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import Field

from .base import DomainModel, new_id, utcnow
from .enums import Outcome


class Episode(DomainModel):
    """Episodic Memory — konkretne doświadczenie.

    Odpowiada na pytanie: „Co wydarzyło się wcześniej?"
    """

    id: str = Field(default_factory=lambda: new_id("ep"))
    task_type: str
    task_description: str
    strategy_used: str
    outcome: Outcome
    score: float = Field(..., ge=0.0, le=1.0)
    lesson: str = ""
    task_keywords: list[str] = Field(default_factory=list)


class Rule(DomainModel):
    """Semantic Memory — trwała ogólna zasada.

    Odpowiada na pytanie: „Czego nauczyliśmy się ogólnie?"
    Tworzona WYŁĄCZNIE przez Learning Engine.
    """

    id: str = Field(default_factory=lambda: new_id("rule"))
    description: str
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    source_task_type: str | None = None
    support_count: int = 0  # ile epizodów potwierdza tę regułę


class StrategyStats(DomainModel):
    """Strategy Memory — statystyki skuteczności strategii."""

    id: str = Field(default_factory=lambda: new_id("strat"))
    strategy_name: str
    total_uses: int = 0
    success_count: int = 0
    failure_count: int = 0
    average_score: float = Field(default=0.0, ge=0.0, le=1.0)
    planner_rating: float = Field(default=0.5, ge=0.0, le=1.0)
    last_used: datetime = Field(default_factory=utcnow)

    def success_rate(self) -> float:
        return self.success_count / self.total_uses if self.total_uses else 0.0


class FailurePattern(DomainModel):
    """Failure Memory — wzorzec błędu.

    Odpowiada na pytanie: „Czego nie robić?"
    """

    id: str = Field(default_factory=lambda: new_id("fail"))
    task_type: str
    failed_strategy: str
    root_cause: str
    lesson: str = ""
    occurrences: int = 1


# --- Rekordy Plannera --------------------------------------------------------


class PlannerDecision(DomainModel):
    """Zapis decyzji Plannera po każdej iteracji."""

    id: str = Field(default_factory=lambda: new_id("pdec"))
    task_id: str
    chosen_strategy: str
    rationale: str = ""
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)


class PlannerExperience(DomainModel):
    """Doświadczenie Plannera po zakończeniu zadania."""

    id: str = Field(default_factory=lambda: new_id("pexp"))
    task_type: str
    selected_strategy: str
    planner_score: float = Field(..., ge=0.0, le=1.0)
    outcome: Outcome
    lessons_learned: str = ""


class PlanReflection(DomainModel):
    """Autorefleksja Plannera po zakończeniu zadania.

    Trafia do pamięci i jest wykorzystywana przy kolejnych decyzjach.
    """

    id: str = Field(default_factory=lambda: new_id("pref"))
    task_id: str
    what_worked: list[str] = Field(default_factory=list)
    what_failed: list[str] = Field(default_factory=list)
    alternative_strategies: list[str] = Field(default_factory=list)
    confidence_adjustment: float = 0.0


# --- Rekord Learning Engine --------------------------------------------------


class Experience(DomainModel):
    """Rekord tworzony przez Learning Engine po każdym zaakceptowanym wyniku."""

    id: str = Field(default_factory=lambda: new_id("exp"))
    task_description: str
    strategy_used: str
    execution_steps: list[str] = Field(default_factory=list)
    verifier_score: float
    planner_score: float
    outcome: Outcome
    lessons_learned: str = ""
    context: dict[str, Any] = Field(default_factory=dict)
