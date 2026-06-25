"""Konkretne zdarzenia domenowe publikowane na Event Bus."""
from __future__ import annotations

from typing import Any

from pydantic import Field

from .base import Event


class TaskCreated(Event):
    type: str = "task.created"


class PlanGenerated(Event):
    type: str = "plan.generated"
    strategy_name: str = ""
    iteration: int = 1
    confidence: float = 0.5


class PlanRevised(Event):
    type: str = "plan.revised"
    new_strategy: str = ""
    iteration: int = 2


class WorkerStarted(Event):
    type: str = "worker.started"
    plan_id: str = ""


class WorkerCompleted(Event):
    type: str = "worker.completed"
    result_preview: str = ""
    tools_used: list[str] = Field(default_factory=list)
    execution_time: float = 0.0


class WorkerFailed(Event):
    type: str = "worker.failed"
    error: str = ""


class VerifierEvaluation(Event):
    type: str = "verifier.evaluation"
    score: float = 0.0
    status: str = ""


class VerifierAccepted(Event):
    type: str = "verifier.accepted"
    score: float = 0.0


class VerifierRejected(Event):
    type: str = "verifier.rejected"
    score: float = 0.0
    failure_source: str = ""


class LearningCompleted(Event):
    type: str = "learning.completed"
    new_rules: int = 0
    updated_strategies: int = 0


class MemoryUpdated(Event):
    type: str = "memory.updated"
    store: str = ""  # episodic | semantic | strategy | failure


class PlannerSelfImprovement(Event):
    type: str = "planner.self_improvement_triggered"
    detected_patterns: list[str] = Field(default_factory=list)


class TaskCompleted(Event):
    type: str = "task.completed"
    final_score: float = 0.0
    iterations: int = 1


class TaskFailed(Event):
    type: str = "task.failed"
    reason: str = ""
    iterations: int = 0


__all__ = [
    "TaskCreated",
    "PlanGenerated",
    "PlanRevised",
    "WorkerStarted",
    "WorkerCompleted",
    "WorkerFailed",
    "VerifierEvaluation",
    "VerifierAccepted",
    "VerifierRejected",
    "LearningCompleted",
    "MemoryUpdated",
    "PlannerSelfImprovement",
    "TaskCompleted",
    "TaskFailed",
]
