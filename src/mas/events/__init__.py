"""Warstwa zdarzeń — Event Bus (pub/sub) + kontrakty domenowe."""
from __future__ import annotations

from .base import EVENT_TYPES, Event, EventBusError, EventHandler
from .bus import EventBus
from .domain_events import (
    LearningCompleted,
    MemoryUpdated,
    PlanGenerated,
    PlanRevised,
    PlannerSelfImprovement,
    TaskCompleted,
    TaskCreated,
    TaskFailed,
    VerifierAccepted,
    VerifierEvaluation,
    VerifierRejected,
    WorkerCompleted,
    WorkerFailed,
    WorkerStarted,
)

__all__ = [
    "EventBus",
    "Event",
    "EventHandler",
    "EventBusError",
    "EVENT_TYPES",
    # domena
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
