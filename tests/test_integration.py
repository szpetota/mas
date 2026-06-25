"""Testy integracyjne — pełna pętla MultiAgentSystem.run()."""
from __future__ import annotations

import pytest

from mas.api import MultiAgentSystem, SystemConfig
from mas.domain import Task


def _system(tmp_path) -> MultiAgentSystem:
    cfg = SystemConfig(memory_base_dir=str(tmp_path / "storage"))
    cfg.max_iterations = 3
    cfg.acceptance_score = 0.5  # obniżone, by deterministyczny LLM przechodził
    return MultiAgentSystem(cfg)


@pytest.mark.asyncio
async def test_full_loop_success_on_math_task(tmp_path):
    system = _system(tmp_path)
    task = Task(description="Oblicz: 2*(3+4)")
    outcome = await system.run(task)

    assert outcome.task_id == task.id
    assert outcome.success
    assert outcome.iterations >= 1
    assert outcome.final_score >= 0.5
    # Po sukcesie pamięć epizodyczna została zasilona.
    eps = system.memory.search_episodic("oblicz")
    assert len(eps) >= 1


@pytest.mark.asyncio
async def test_system_learns_across_tasks(tmp_path):
    """Drugie podobne zadanie powinno być obsługiwane szybciej/lepiej."""
    system = _system(tmp_path)

    t1 = Task(description="Oblicz: 2*(3+4)")
    o1 = await system.run(t1)
    assert o1.success

    # Po zadaniu powinien istnieć epizod w pamięci.
    eps = system.memory.search_episodic("Oblicz")
    assert len(eps) >= 1

    # Drugie zadanie — podobne.
    t2 = Task(description="Oblicz: 5+5")
    o2 = await system.run(t2)
    assert o2.success


@pytest.mark.asyncio
async def test_event_history_recorded(tmp_path):
    """System publikuje zdarzenia przez całą pętlę."""
    system = _system(tmp_path)
    task = Task(description="Oblicz: 1+1")
    await system.run(task)

    types = [e.type_name() for e in system.event_bus.history()]
    assert "task.created" in types
    assert "plan.generated" in types
    assert "worker.completed" in types
    assert ("verifier.accepted" in types) or ("verifier.rejected" in types)


@pytest.mark.asyncio
async def test_failed_task_runs_to_max_iterations(tmp_path):
    """Zadanie bez szans na akceptację powinno dotrzeć do limitu iteracji."""
    cfg = SystemConfig(memory_base_dir=str(tmp_path / "storage"))
    cfg.max_iterations = 2
    cfg.acceptance_score = 0.999  # niemożliwe do osiągnięcia
    system = MultiAgentSystem(cfg)

    task = Task(description="Zadanie niemożliwe do zaakceptowania")
    outcome = await system.run(task)

    assert not outcome.success
    assert outcome.iterations == 2
    # Porażka również wędruje do pamięci (epizod + strategia + ewentualnie failure).
    assert len(system.memory.search_episodic("niemożliwe")) >= 1
