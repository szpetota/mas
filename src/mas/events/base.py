"""Bazowa klasa zdarzeń i kontrakty event-driven.

Zdarzenia są wartościami (immutable) przenoszącymi informacje o faktach
działających się w systemie. Producenci nie wiedzą nic o konsumentach.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Callable, Coroutine

from pydantic import BaseModel, ConfigDict, Field

from mas.domain.base import new_id, utcnow

# Handler: funkcja sync lub async przyjmująca zdarzenie.
EventHandler = Callable[["Event"], Any]


class Event(BaseModel):
    """Bazowe zdarzenie systemowe.

    Każde zdarzenie ma:
    - id (korelacja),
    - timestamp,
    - task_id (korelacja zadania, jeśli dotyczy),
    - payload.
    """

    model_config = ConfigDict(extra="forbid", arbitrary_types_allowed=True)

    id: str = Field(default_factory=lambda: new_id("evt"))
    timestamp: datetime = Field(default_factory=utcnow)
    task_id: str | None = None
    type: str = ""

    def type_name(self) -> str:
        return self.type or type(self).__name__


class EventBusError(RuntimeError):
    """Błąd publikacji/handlowania zdarzenia."""


# Lista typów zdarzeń — dokumentuje przepływ informacji w systemie.
EVENT_TYPES: tuple[str, ...] = (
    "task.created",
    "plan.generated",
    "plan.revised",
    "worker.started",
    "worker.completed",
    "worker.failed",
    "verifier.evaluation",
    "verifier.rejected",
    "verifier.accepted",
    "learning.completed",
    "memory.updated",
    "planner.self_improvement_triggered",
    "task.completed",
    "task.failed",
)
