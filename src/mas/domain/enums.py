"""Enumeracje domenowe — wspólny słownik pojęć dla wszystkich agentów."""
from __future__ import annotations

from enum import Enum


class TaskStatus(str, Enum):
    """Cykl życia pojedynczego zadania."""

    CREATED = "created"
    PLANNING = "planning"
    EXECUTING = "executing"
    VERIFYING = "verifying"
    LEARNING = "learning"
    COMPLETED = "completed"
    FAILED = "failed"
    REJECTED = "rejected"


class VerificationStatus(str, Enum):
    """Wynik weryfikacji Workera."""

    ACCEPTED = "accepted"
    REJECTED = "rejected"


class FailureSourceKind(str, Enum):
    """Źródło błędu wg Root Cause Analysis.

    Wartości odpowiadają sekcji "ROOT CAUSE ANALYSIS" specyfikacji.
    """

    PLANNER = "planner"
    WORKER = "worker"
    MEMORY = "memory"
    TOOL = "tool"
    MIXED = "mixed"


class Outcome(str, Enum):
    """Rezultat całego zadania (sukces / porażka)."""

    SUCCESS = "success"
    FAILURE = "failure"
    PARTIAL = "partial"


class ReasoningMode(str, Enum):
    """Obsługiwane tryby zaawansowanego reasoningu.

    Patrz sekcja "OBSŁUGA ZAAWANSOWANEGO REASONINGU".
    """

    CHAIN_OF_THOUGHT = "chain_of_thought"
    TREE_OF_THOUGHTS = "tree_of_thoughts"
    REFLECTION = "reflection"
    SELF_CRITIQUE = "self_critique"
    DEBATE = "debate"
    REACT = "react"
    TOOL_CALLING = "tool_calling"
    PLANNING_GRAPH = "planning_graph"


class AgentRole(str, Enum):
    """Role agentów w systemie (wielu workerów / verifierów)."""

    PLANNER = "planner"
    WORKER = "worker"
    VERIFIER = "verifier"
    SUPERVISOR = "supervisor"  # przyszłe rozszerzenie
