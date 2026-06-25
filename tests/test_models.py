"""Testy modeli domenowych."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from mas.domain import (
    Episode,
    FailureSource,
    FailureSourceKind,
    Outcome,
    Plan,
    PlannerEvaluation,
    PlanReflection,
    Rule,
    StrategyStats,
    Task,
    VerificationResult,
    VerificationStatus,
    WorkerResult,
)


def test_task_defaults_and_type_hint():
    t = Task(description="Zrób przegląd literatury z dziedziny fizyki")
    assert t.status.value == "created"
    assert t.id.startswith("task_")
    assert t.task_type_hint() == "general"  # brak słów-klucz


@pytest.mark.parametrize(
    "description, expected",
    [
        ("Napisz klasę Python do parsowania", "code"),
        ("Zaimplementuj funkcję liczącą sumę", "code"),
        ("Analiza danych z pliku CSV", "data"),
        ("Oblicz sumę dwóch liczb", "math"),
        ("Przetłumacz tekst na angielski", "text"),
    ],
)
def test_task_type_hints(description: str, expected: str):
    assert Task(description=description).task_type_hint() == expected


def test_verification_result_status_enum():
    v = VerificationResult(status=VerificationStatus.ACCEPTED, score=0.9)
    assert v.status == VerificationStatus.ACCEPTED
    with pytest.raises(ValidationError):
        VerificationResult(status="bogus", score=0.5)  # type: ignore[arg-type]


def test_verification_result_score_range():
    with pytest.raises(ValidationError):
        VerificationResult(status=VerificationStatus.REJECTED, score=1.5)
    with pytest.raises(ValidationError):
        VerificationResult(status=VerificationStatus.REJECTED, score=-0.1)


def test_planner_evaluation_average():
    p = PlannerEvaluation(
        understanding_score=1.0,
        strategy_score=0.0,
        decomposition_score=0.5,
        memory_usage_score=0.5,
        efficiency_score=0.5,
    )
    assert p.average() == pytest.approx(0.5)


def test_failure_source_enum_values():
    assert {e.value for e in FailureSourceKind} == {"planner", "worker", "memory", "tool", "mixed"}
    f = FailureSource(source=FailureSourceKind.PLANNER, confidence=0.8, explanation="x")
    assert f.source == FailureSourceKind.PLANNER


def test_strategy_stats_success_rate():
    s = StrategyStats(strategy_name="x", total_uses=10, success_count=7)
    assert s.success_rate() == pytest.approx(0.7)
    s_empty = StrategyStats(strategy_name="y")
    assert s_empty.success_rate() == 0.0


def test_rule_confidence_range():
    r = Rule(description="test", confidence=0.9)
    assert 0.0 <= r.confidence <= 1.0
    with pytest.raises(ValidationError):
        Rule(description="x", confidence=2.0)


def test_plan_iteration_and_ordered_steps():
    t = Task(description="zadanie")
    p = Plan(task_id=t.id, strategy_name="direct_execution", iteration=1)
    assert p.ordered_steps() == []
    assert p.confidence == 0.5


def test_worker_result_defaults():
    w = WorkerResult()
    assert w.result is None
    assert w.execution_log == []
    assert w.tools_used == []
