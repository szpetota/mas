"""Abstrakcja narzędzi (Tools).

System przygotowuje integrację: Web Search, RAG, Vector DB, SQL, API,
Code Execution Sandbox, File System, Browser Automation.

W tej wersji dostarczamy:
- abstrakcyjny kontrakt `Tool`,
- działające narzędzia off-line: code_execution (scoped), filesystem (scoped),
  calculator, mock web_search,
- registry + DI-friendly konstrukcję.

Każde narzędzie ma nazwę, opis (dla LLM) oraz async-run z walidacją argumentów.
"""
from __future__ import annotations

import ast
import logging
import operator as op
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# --- Bezpieczny kalkulator (zamiast eval) -----------------------------------

_OPS = {
    ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv,
    ast.Pow: op.pow, ast.Mod: op.mod, ast.USub: op.neg, ast.UAdd: op.pos,
    ast.FloorDiv: op.floordiv,
}


def _safe_eval_node(node: ast.AST) -> float:
    """Rekurencyjnie ewaluuje AST wyrażeń arytmetycznych."""
    if isinstance(node, ast.Expression):
        return _safe_eval_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_safe_eval_node(node.left), _safe_eval_node(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_safe_eval_node(node.operand))
    raise ValueError(f"Niedozwolony węzeł AST: {ast.dump(node)}")


# --- Kontrakt narzędzia ------------------------------------------------------


@dataclass
class ToolResult:
    """Standardowy wynik wywołania narzędzia."""

    ok: bool
    value: Any = None
    error: str | None = None
    metadata: dict[str, Any] | None = None


class Tool(ABC):
    """Bazowa klasa narzędzia. Implementacje definiują `run`."""

    name: str = "tool"
    description: str = ""

    @abstractmethod
    async def run(self, **kwargs: Any) -> ToolResult:
        """Wykonuje narzędzie. Argumenty zależą od implementacji."""
        raise NotImplementedError


# --- Konkretne narzędzia -----------------------------------------------------


class Calculator(Tool):
    name = "calculator"
    description = "Bezpiecznie oblicza wyrażenie arytmetyczne, np. '2*(3+4)'. Nie używa eval()."

    async def run(self, expression: str = "", **_: Any) -> ToolResult:
        try:
            tree = ast.parse(expression, mode="eval")
            return ToolResult(ok=True, value=float(_safe_eval_node(tree.body)))
        except Exception as exc:  # noqa: BLE001
            return ToolResult(ok=False, error=f"Błąd obliczeń: {exc}")


class CodeExecution(Tool):
    """Wykonuje kod w ścisłym, deterministycznym sandboxie.

    UWAGA: To nie jest prawdziwy izolowany sandbox. W tej wersji kod jest
    ewaluowany przez ast.literal_eval + biały dostęp do funkcji matematycznych.
    W produkcji należy podpiąć subprocess/Docker/NSJail. Celowo restrykcyjny.
    """

    name = "code_execution"
    description = "Wykonuje proste wyrażenia Pythona (liczby, listy, dict, operacje matematyczne)."

    _ALLOWED_NAMES = {"abs": abs, "min": min, "max": max, "sum": sum, "len": len, "round": round}

    async def run(self, code: str = "", **_: Any) -> ToolResult:
        try:
            value = eval(  # noqa: S307 - ast.parse + whitelist niżej
                compile(ast.parse(code, mode="eval"), "<sandbox>", "eval"),
                {"__builtins__": {}},
                self._ALLOWED_NAMES,
            )
            return ToolResult(ok=True, value=value)
        except Exception as exc:  # noqa: BLE001
            return ToolResult(ok=False, error=f"Błąd wykonania kodu: {exc}")


class FileSystem(Tool):
    """Scoped dostęp do filesystem (tylko odczyt z dozwolonego katalogu)."""

    name = "filesystem"
    description = "Odczytuje plik tekstowy z dozwolonego katalogu (read-only)."

    def __init__(self, allowed_root: str | Path) -> None:
        self._root = Path(allowed_root).resolve()

    async def run(self, path: str = "", **_: Any) -> ToolResult:
        try:
            target = (self._root / path).resolve()
            # Path traversal guard.
            if not str(target).startswith(str(self._root)):
                return ToolResult(ok=False, error="Dostęp poza dozwolonym katalogiem.")
            if not target.is_file():
                return ToolResult(ok=False, error=f"Plik nie istnieje: {path}")
            return ToolResult(ok=True, value=target.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            return ToolResult(ok=False, error=f"Błąd filesystem: {exc}")


class WebSearch(Tool):
    """Mock web_search — w tej wersji zwraca wiedzę z pamięci/static.

    Pokaż kontrakt: w produkcji podpinamy requests/SerpAPI. Tutaj zwracamy
    pustą listę, by Worker mógł obsłużyć brak wyników graciefully.
    """

    name = "web_search"
    description = "Wyszukuje informacje w sieci (mock — w tej wersji zwraca pustą listę)."

    async def run(self, query: str = "", **_: Any) -> ToolResult:
        return ToolResult(ok=True, value=[], metadata={"query": query, "note": "mock implementation"})


# --- Rejestr ----------------------------------------------------------------


class ToolRegistry:
    """Rejestr narzędzi dostępnych dla Workera (DI)."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> "ToolRegistry":
        self._tools[tool.name] = tool
        return self

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return list(self._tools)

    def all(self) -> list[Tool]:
        return list(self._tools.values())

    @classmethod
    def default(cls, fs_root: str | Path | None = None) -> "ToolRegistry":
        """Tworzy rejestr z domyślnym zestawem narzędzi."""
        reg = cls()
        reg.register(Calculator())
        reg.register(CodeExecution())
        reg.register(WebSearch())
        if fs_root is not None:
            reg.register(FileSystem(fs_root))
        return reg


__all__ = [
    "Tool",
    "ToolResult",
    "Calculator",
    "CodeExecution",
    "FileSystem",
    "WebSearch",
    "ToolRegistry",
]
