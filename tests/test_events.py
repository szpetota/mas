"""Testy Event Bus."""
from __future__ import annotations

import asyncio

import pytest

from mas.events import EventBus, TaskCreated


@pytest.mark.asyncio
async def test_event_bus_dispatch_to_subscriber():
    bus = EventBus()
    received: list = []
    bus.subscribe("task.created", lambda e: received.append(e))

    evt = TaskCreated(task_id="t1")
    await bus.publish(evt)

    assert len(received) == 1
    assert received[0].task_id == "t1"


@pytest.mark.asyncio
async def test_event_bus_wildcard():
    bus = EventBus()
    all_events: list = []
    bus.subscribe("*", lambda e: all_events.append(e))

    await bus.publish(TaskCreated(task_id="t1"))
    await bus.publish(TaskCreated(task_id="t2"))

    assert len(all_events) == 2


@pytest.mark.asyncio
async def test_event_bus_async_handler_supported():
    bus = EventBus()
    seen: list = []

    async def handler(e):
        await asyncio.sleep(0)
        seen.append(e.task_id)

    bus.subscribe("task.created", handler)
    await bus.publish(TaskCreated(task_id="t1"))
    assert seen == ["t1"]


@pytest.mark.asyncio
async def test_handler_exception_does_not_break_bus():
    bus = EventBus()
    received: list = []

    def bad(_):
        raise RuntimeError("boom")

    bus.subscribe("task.created", bad)
    bus.subscribe("task.created", lambda e: received.append(e))
    await bus.publish(TaskCreated(task_id="t1"))

    assert len(received) == 1  # drugi handler nadal dostał zdarzenie


@pytest.mark.asyncio
async def test_unsubscribe():
    bus = EventBus()
    received: list = []
    unsub = bus.subscribe("task.created", lambda e: received.append(e))
    await bus.publish(TaskCreated(task_id="t1"))
    assert len(received) == 1
    unsub()
    await bus.publish(TaskCreated(task_id="t2"))
    assert len(received) == 1  # nic nie doszło
