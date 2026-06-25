"""Asynchroniczny Event Bus.

Implementacja:
- wiele handlerów na typ zdarzenia,
- wildcard "*" odbiera wszystkie zdarzenia (przydatne do logowania/audytu),
- handlery mogą być sync lub async (wykrywamy korutyny),
- błąd jednego handlera nie przerywa pozostałych (izolacja).
"""
from __future__ import annotations

import asyncio
import inspect
import logging
from collections import defaultdict
from typing import Any, Awaitable, Callable

from .base import EVENT_TYPES, Event, EventBusError

logger = logging.getLogger(__name__)

Handler = Callable[[Event], Any]


class EventBus:
    """Wewnętrzny, asynchroniczny szyna zdarzeń (pub/sub).

    Nie używa zewnętrznych brokerów — wystarcza do orchestracji w jednym
    procesie. Architektura pozwala podmienić implementację na Redis/Kafka
    bez zmiany kontraktu `Event` i handlerów.
    """

    def __init__(self) -> None:
        self._handlers: dict[str, list[Handler]] = defaultdict(list)
        self._history: list[Event] = []

    def subscribe(self, event_type: str, handler: Handler) -> Callable[[], None]:
        """Rejestruje handlera; zwraca funkcję do wyrejestrowania."""
        if event_type != "*" and event_type not in EVENT_TYPES:
            logger.warning("Subskrypcja nieistniejącego typu zdarzenia: %s", event_type)
        self._handlers[event_type].append(handler)

        def _unsubscribe() -> None:
            try:
                self._handlers[event_type].remove(handler)
            except ValueError:
                pass

        return _unsubscribe

    async def publish(self, event: Event) -> None:
        """Publikuje zdarzenie do wszystkich zainteresowanych handlerów."""
        self._history.append(event)
        type_name = event.type_name()
        targets = [*self._handlers.get(type_name, []), *self._handlers.get("*", [])]
        logger.debug("Publish %s -> %d handler(s)", type_name, len(targets))

        # Równoległe wywołanie niezależnych handlerów.
        await asyncio.gather(
            *(self._invoke(handler, event) for handler in targets),
            return_exceptions=False,
        )

    @staticmethod
    async def _invoke(handler: Handler, event: Event) -> None:
        try:
            result = handler(event)
            if inspect.isawaitable(result):
                await result
        except Exception as exc:  # noqa: BLE001 - izolacja handlera
            logger.exception("Handler %s rzucił wyjątek: %s", getattr(handler, "__name__", handler), exc)
            # Nie propagujemy — jeden błąd nie rozbija pętli.

    def history(self, event_type: str | None = None) -> list[Event]:
        if event_type is None:
            return list(self._history)
        return [e for e in self._history if e.type_name() == event_type]

    def clear(self) -> None:
        self._history.clear()


__all__ = ["EventBus", "Event", "EventBusError", "EVENT_TYPES", "Handler"]
