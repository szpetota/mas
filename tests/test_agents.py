"""Testy agentów (Planner, Worker, Verifier, Learning Engine)."""
from __future__ import annotations

import pytest

from mas.agents import LearningEngine, Planner, Verifier, Worker
from mas.agents.base import AgentContext
from mas.domain import (
    FailureSourceKind,
    Outcome,
    Task,
    VerificationStatus,
    WorkerResult,
)
from mas.domain.task import WorkingMemory
from mas.events.bus import EventBus
from mas.llm import DeterministicLLMClient
from mas.memory.system import MemorySystem
from mas.strategies import StrategyLibrary
from mas.tools import ToolRegistry


@pytest.fixture
def ctx(memory, event_bus):
    return AgentContext(llm=DeterministicLLMClient(), event_bus=event_bus, memory=memory)


# --- Planner ----------------------------------------------------------------


@pytest.mark.asyncio
async def test_planner_creates_plan_with_steps(ctx):
    planner = Planner(ctx, StrategyLibrary())
    task = Task(description="Napisz funkcję sumującą listę")
    wm = ctx.memory.create_working_memory(task)
    plan = await planner.create_plan(task, wm)

    assert plan.strategy_name in StrategyLibrary().names()
    assert len(plan.steps) >= 1
    assert plan.iteration == 1
    assert "retrieval" in plan.memory_context


@pytest.mark.asyncio
async def test_planner_revise_changes_strategy(ctx):
    planner = Planner(ctx, StrategyLibrary())
    task = Task(description="Zadanie złożone")
    wm = ctx.memory.create_working_memory(task)
    first = await planner.create_plan(task, wm)
    second = await planner.revise_plan(task, wm, "feedback test", "planner")

    assert second.iteration == 2
    # Historia rośnie.
    assert len(wm.plan_history) == 2


# --- Worker -----------------------------------------------------------------


@pytest.mark.asyncio
async def test_worker_executes_and_returns_result(ctx):
    worker = Worker(ctx, ToolRegistry.default())
    task = Task(description="Oblicz: 2*(3+4)")
    planner = Planner(ctx, StrategyLibrary())
    wm = ctx.memory.create_working_memory(task)
    plan = await planner.create_plan(task, wm)

    result = await worker.execute(task, plan)
    assert isinstance(result, WorkerResult)
    assert result.result is not None
    assert result.execution_log  # niepusty log


# --- Verifier ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_verifier_accepts_good_result(ctx):
    verifier = Verifier(ctx, acceptance_score=0.5)
    task = Task(description="zadanie", requirements=[])
    from mas.domain import Plan

    plan = Plan(task_id=task.id, strategy_name="direct_execution")
    wr = WorkerResult(result={"result": 42, "kind": "arithmetic"}, execution_log=["Krok 1: zakończony."])
    v, p, f = await verifier.verify(task, plan, wr, iteration=1)
    assert v.status == VerificationStatus.ACCEPTED
    assert f is None  # brak root cause przy sukcesie
    assert 0.0 <= p.average() <= 1.0


@pytest.mark.asyncio
async def test_verifier_rejects_empty_result_and_produces_root_cause(ctx):
    verifier = Verifier(ctx, acceptance_score=0.9)
    task = Task(description="zadanie")
    from mas.domain import Plan

    plan = Plan(task_id=task.id, strategy_name="direct_execution")
    wr = WorkerResult(result=None, execution_log=[])
    v, p, f = await verifier.verify(task, plan, wr, iteration=1)
    assert v.status == VerificationStatus.REJECTED
    assert f is not None
    assert f.source in {FailureSourceKind.WORKER, FailureSourceKind.MIXED, FailureSourceKind.PLANNER}


# --- Learning Engine --------------------------------------------------------


@pytest.mark.asyncio
async def test_learning_engine_updates_all_stores_on_success(ctx):
    from mas.domain import (
        PlannerEvaluation,
        VerificationResult,
    )
    from mas.domain import Plan

    learning = LearningEngine(ctx, rule_promotion_count=2, min_confidence_for_rule=0.5)
    task = Task(description="Napisz parser")
    plan = Plan(task_id=task.id, strategy_name="decompose_and_solve")
    wr = WorkerResult(result={"result": "ok"}, execution_log=["Krok 1: zakończony."])
    v = VerificationResult(status=VerificationStatus.ACCEPTED, score=0.9, feedback="ok")
    p = PlannerEvaluation(
        understanding_score=0.9,
        strategy_score=0.8,
        decomposition_score=0.8,
        memory_usage_score=0.7,
        efficiency_score=1.0,
    )

    exp = await learning.learn(task, plan, wr, v, p, None, Outcome.SUCCESS, 1)
    assert exp.outcome == Outcome.SUCCESS

    # Episodic i Strategy zostały zaktualizowane.
    assert len(ctx.memory.search_episodic("parser")) >= 1
    stats = ctx.memory.strategy_by_name("decompose_and_solve")
    assert stats is not None and stats.total_uses == 1


@pytest.mark.asyncio
async def test_learning_engine_promotes_rule_after_repeated_success(ctx):
    from mas.domain import (
        PlannerEvaluation,
        VerificationResult,
    )
    from mas.domain import Plan

    learning = LearningEngine(ctx, rule_promotion_count=2, min_confidence_for_rule=0.5)

    async def run_once():
        task = Task(description="Napisz parser PDF")
        plan = Plan(task_id=task.id, strategy_name="decompose_and_solve")
        wr = WorkerResult(result={"result": "ok"}, execution_log=["Krok 1: zakończony."])
        v = VerificationResult(status=VerificationStatus.ACCEPTED, score=0.9, feedback="ok")
        p = PlannerEvaluation(
            understanding_score=0.9,
            strategy_score=0.8,
            decomposition_score=0.8,
            memory_usage_score=0.7,
            efficiency_score=1.0,
        )
        await learning.learn(task, plan, wr, v, p, None, Outcome.SUCCESS, 1)

    await run_once()
    assert len(ctx.memory.all_rules()) == 0  # jeszcze nie
    await run_once()
    rules = ctx.memory.all_rules()
    assert len(rules) >= 1  # promowana reguła semantyczna
