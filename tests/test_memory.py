"""Testy pamięci systemu."""
from __future__ import annotations

import pytest

from mas.domain import Episode, FailurePattern, Outcome, Rule, StrategyStats
from mas.memory import jaccard, score, tokenize


@pytest.mark.asyncio
async def test_episodic_search_returns_similar(memory):
    from mas.domain import Episode, Outcome

    e1 = Episode(
        task_type="code",
        task_description="Napisz parser PDF",
        strategy_used="decompose_and_solve",
        outcome=Outcome.SUCCESS,
        score=0.9,
        lesson="parser wymaga obsługi kodowania",
    )
    await memory.learning_add_episode(e1)
    results = memory.search_episodic("parser PDF do tekstu")
    assert len(results) >= 1
    assert results[0].task_description == "Napisz parser PDF"


@pytest.mark.asyncio
async def test_strategy_ranking_orders_by_success(memory):
    await memory.learning_update_strategy("a", success=True, score=0.9)
    await memory.learning_update_strategy("a", success=True, score=0.9)
    await memory.learning_update_strategy("b", success=False, score=0.2)

    ranking = memory.strategy_ranking()
    assert ranking[0].strategy_name == "a"
    assert ranking[0].success_rate() == 1.0
    assert ranking[1].strategy_name == "b"


@pytest.mark.asyncio
async def test_rule_upsert_strengthens_existing(memory):
    r1 = Rule(description="Waliduj dane wejściowe", confidence=0.6, support_count=1)
    await memory.learning_upsert_rule(r1)
    r2 = Rule(description="Waliduj dane wejściowe", confidence=0.7, support_count=1)
    await memory.learning_upsert_rule(r2)

    rules = memory.all_rules()
    assert len(rules) == 1  # nie duplikat
    assert rules[0].support_count == 2  # wzmocniona


@pytest.mark.asyncio
async def test_failure_pattern_accumulates(memory):
    p1 = FailurePattern(task_type="data", failed_strategy="x", root_cause="a", lesson="l1")
    p2 = FailurePattern(task_type="data", failed_strategy="x", root_cause="a", lesson="l2")
    await memory.learning_record_failure_pattern(p1)
    await memory.learning_record_failure_pattern(p2)

    fails = memory.relevant_failures("data")
    assert any(f.task_type == "data" for f in fails)
    assert fails[0].occurrences == 2


def test_tokenize_removes_stopwords():
    tokens = tokenize("Napisz kod w Pythonie do analizy danych")
    assert "kod" in tokens
    assert "w" not in tokens  # stopword


def test_score_identical_strings_is_high():
    assert score("parser pdf", "parser pdf") == pytest.approx(1.0)


def test_score_disjoint_strings_is_zero():
    assert score("abc", "xyz") == 0.0


def test_jaccard_basic():
    assert jaccard(["a", "b"], ["b", "c"]) == pytest.approx(1 / 3)


@pytest.mark.asyncio
async def test_working_memory_lifecycle(memory):
    from mas.domain import Task

    t = Task(description="x")
    wm = memory.create_working_memory(t)
    assert memory.get_working_memory(t.id) is wm
    memory.drop_working_memory(t.id)
    assert memory.get_working_memory(t.id) is None
