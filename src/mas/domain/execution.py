"""Modele wyników działania agentów.

Sekcje specyfikacji:
- Worker → WorkerResult, ExecutionTrace,
- Verifier → VerificationResult, PlannerEvaluation, FailureSource, VerificationRecord.
"""
from __future__ import annotations

from typing import Any

from pydantic import Field

from .base import DomainModel, new_id
from .enums import FailureSourceKind, VerificationStatus


class WorkerResult(DomainModel):
    """Wynik wykonania planu przez Workera (zgodnie ze specyfikacją)."""

    result: Any = None
    execution_log: list[str] = Field(default_factory=list)
    reasoning: str = ""
    tools_used: list[str] = Field(default_factory=list)
    execution_time: float = 0.0  # sekundy


class ExecutionTrace(DomainModel):
    """Ślad wykonania zapisywany przez Workera (read-only wiedza)."""

    task_id: str
    plan_id: str
    actions: list[str] = Field(default_factory=list)
    tools_used: list[str] = Field(default_factory=list)
    execution_time: float = 0.0
    observations: list[str] = Field(default_factory=list)


class VerificationResult(DomainModel):
    """Ocena rezultatu Workera przez Verifiera."""

    status: VerificationStatus
    score: float = Field(..., ge=0.0, le=1.0)
    feedback: str = ""
    detected_problems: list[str] = Field(default_factory=list)


class PlannerEvaluation(DomainModel):
    """Meta-weryfikacja decyzji Plannera.

    Przykład z specyfikacji pokazuje, że poszczególne składowe mogą się
    mocno różnić (np. strategy_score=0.35), co jest sygnałem do nauki.
    """

    understanding_score: float = Field(..., ge=0.0, le=1.0)
    strategy_score: float = Field(..., ge=0.0, le=1.0)
    decomposition_score: float = Field(..., ge=0.0, le=1.0)
    memory_usage_score: float = Field(..., ge=0.0, le=1.0)
    efficiency_score: float = Field(..., ge=0.0, le=1.0)
    comments: str = ""

    def average(self) -> float:
        vals = [
            self.understanding_score,
            self.strategy_score,
            self.decomposition_score,
            self.memory_usage_score,
            self.efficiency_score,
        ]
        return sum(vals) / len(vals)


class FailureSource(DomainModel):
    """Root Cause Analysis — wskazuje źródło problemu."""

    source: FailureSourceKind
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    explanation: str = ""


class VerificationRecord(DomainModel):
    """Trwały rekord weryfikacji (zapisywany w pamięci przez Verifiera).

    Uwaga: to jest metadane oceny, NIE wiedza trwała domeny.
    """

    id: str = Field(default_factory=lambda: new_id("verif"))
    task_id: str
    score: float
    planner_score: float
    failure_source: FailureSourceKind | None = None
    comments: str = ""
