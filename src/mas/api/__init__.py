"""Publiczne API systemu wieloagentowego.

Przykład użycia:

>>> import asyncio
>>> from mas.api import MultiAgentSystem, SystemConfig
>>> from mas.domain import Task
>>> system = MultiAgentSystem()
>>> task = Task(description="Oblicz: 2*(3+4)")
>>> outcome = asyncio.run(system.run(task))
>>> print(outcome.summary())
"""
from __future__ import annotations

from .config import SystemConfig
from .system import MultiAgentSystem, TaskOutcome

__all__ = ["MultiAgentSystem", "TaskOutcome", "SystemConfig"]
