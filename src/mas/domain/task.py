"""Modele zadań i planów.

Implementują sekcje specyfikacji:
- Task (wejście systemu),
- Plan (dekompozycja problemu przez Plannera),
- WorkingMemory (krótkoterminowa pamięć pojedynczego zadania).
"""
from __future__ import annotations

from typing import Any

from pydantic import Field

from .base import DomainModel, new_id
from .enums import ReasoningMode, TaskStatus


class Task(DomainModel):
    """Zadanie użytkownika — jedyne wejście do systemu."""

    id: str = Field(default_factory=lambda: new_id("task"))
    description: str
    requirements: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    context: dict[str, Any] = Field(default_factory=dict)
    status: TaskStatus = TaskStatus.CREATED

    def task_type_hint(self) -> str:
        """Heurystyczna kategoryzacja typu zadania (dla retrievalu pamięci).

        Bardzo prosta: opiera się na słowach-kluczach (po normalizacji polskich
        znaków i stemingu). W produkcji zastąpić embedderem lub LLM, ale
        kontrakt pozostaje ten sam.
        """
        import unicodedata

        # Normalizacja diakrytyków: "klasę" -> "klase", "równanie" -> "rownanie".
        text = unicodedata.normalize("NFKD", self.description)
        text = "".join(c for c in text if not unicodedata.combining(c)).lower()

        # Kolejność ma znaczenie: code i data przed text (czasownik "napisz"
        # pojawia się też w zadaniach kodu, więc text nie może go pochłaniać).
        rules = [
            ("code", ["kod", "code", "funkcj", "implement", "parser", "pars", "klas", "klase"]),
            ("data", ["dane", "data", "analiz", "csv", "json", "sql"]),
            ("math", ["oblicz", "liczb", "rownan", "math", "wylicz"]),
            ("text", ["tekst", "streszcz", "przetlumacz", "tlumacz"]),
        ]
        for label, keywords in rules:
            if any(k in text for k in keywords):
                return label
        return "general"


class PlanStep(DomainModel):
    """Pojedynczy krok planu — atomowa jednostka pracy Workera."""

    id: str = Field(default_factory=lambda: new_id("step"))
    order: int
    description: str
    tool_hints: list[str] = Field(default_factory=list)
    expected_output: str | None = None


class Plan(DomainModel):
    """Plan wygenerowany przez Plannera.

    Przechowuje wybraną strategię, tryb reasoningu, kroki oraz uzasadnienie.
    """

    id: str = Field(default_factory=lambda: new_id("plan"))
    task_id: str
    strategy_name: str
    reasoning_mode: ReasoningMode = ReasoningMode.CHAIN_OF_THOUGHT
    steps: list[PlanStep] = Field(default_factory=list)
    rationale: str = ""
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    memory_context: dict[str, Any] = Field(default_factory=dict)
    iteration: int = 1

    def ordered_steps(self) -> list[PlanStep]:
        return sorted(self.steps, key=lambda s: s.order)


class WorkingMemory(DomainModel):
    """Krótkoterminowa pamięć pojedynczego zadania.

    Żyje tylko podczas realizacji zadania, po czym jest usuwana.
    """

    id: str = Field(default_factory=lambda: new_id("wm"))
    task_id: str
    current_plan: Plan | None = None
    iteration_count: int = 0
    verifier_feedback: list[str] = Field(default_factory=list)
    intermediate_results: list[Any] = Field(default_factory=list)
    plan_history: list[Plan] = Field(default_factory=list)

    def push_feedback(self, feedback: str) -> None:
        self.verifier_feedback.append(feedback)

    def record_iteration(self, plan: Plan) -> None:
        self.iteration_count += 1
        self.current_plan = plan
        self.plan_history.append(plan)
