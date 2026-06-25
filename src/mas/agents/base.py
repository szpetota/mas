"""Bazowa klasa agenta — wspólna infrastruktura (DI, logging, events).

Wszyscy agenci (Planner, Worker, Verifier, Supervisor) dziedziczą po
`Agent`, dzięki czemu mają:
- spójny dostęp do LLM, Event Bus, memory,
- spójny logging,
- identyfikator i rolę.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING

from mas.domain.enums import AgentRole
from mas.events.bus import EventBus
from mas.llm.client import LLMClient

if TYPE_CHECKING:
    from mas.memory.system import MemorySystem


@dataclass
class AgentContext:
    """Zależności wstrzykiwane do każdego agenta (Dependency Injection)."""

    llm: LLMClient
    event_bus: EventBus
    memory: "MemorySystem"


class Agent:
    """Bazowy agent. Konkretne agenci nadpisują metodę działającą."""

    role: AgentRole = AgentRole.PLANNER

    def __init__(self, ctx: AgentContext, agent_id: str | None = None) -> None:
        self.ctx = ctx
        self.id = agent_id or f"{self.role.value}_{id(self) & 0xFFFF:x}"
        self.logger = logging.getLogger(f"mas.{self.role.value}")

    async def _publish(self, event) -> None:  # type: ignore[no-untyped-def]
        """Skrót do publikacji zdarzeń."""
        await self.ctx.event_bus.publish(event)


__all__ = ["Agent", "AgentContext"]
