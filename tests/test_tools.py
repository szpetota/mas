"""Testy narzędzi i strategii."""
from __future__ import annotations

import pytest

from mas.strategies import StrategyLibrary
from mas.tools import Calculator, CodeExecution, ToolRegistry, WebSearch


@pytest.mark.asyncio
async def test_calculator_basic():
    calc = Calculator()
    res = await calc.run(expression="2*(3+4)")
    assert res.ok
    assert res.value == 14.0


@pytest.mark.asyncio
async def test_calculator_rejects_invalid():
    calc = Calculator()
    res = await calc.run(expression="__import__('os')")
    assert not res.ok


@pytest.mark.asyncio
async def test_code_execution_whitelist():
    ce = CodeExecution()
    res = await ce.run(code="[1, 2, 3]")
    assert res.ok
    assert res.value == [1, 2, 3]


@pytest.mark.asyncio
async def test_code_execution_blocks_dangerous():
    ce = CodeExecution()
    res = await ce.run(code="open('x')")
    assert not res.ok


@pytest.mark.asyncio
async def test_web_search_mock_returns_empty():
    ws = WebSearch()
    res = await ws.run(query="test")
    assert res.ok
    assert res.value == []


def test_tool_registry_default():
    reg = ToolRegistry.default()
    names = reg.names()
    assert "calculator" in names
    assert "code_execution" in names
    assert "web_search" in names


def test_strategy_library_defaults():
    lib = StrategyLibrary()
    names = lib.names()
    assert "direct_execution" in names
    assert "decompose_and_solve" in names
    assert len(names) >= 5


def test_strategy_library_get_returns_none_for_unknown():
    lib = StrategyLibrary()
    assert lib.get("nieistniejaca") is None
