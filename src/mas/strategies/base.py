"""Strategie działania Plannera.

Strategia to nazwany wzorzec podejścia do zadania: opisuje tok rozumowania,
preferowane narzędzia, tryb reasoningu i liczbę kroków. Strategie są
ewoluujące — ich skuteczność jest śledzona w Strategy Memory.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from mas.domain.enums import ReasoningMode


@dataclass(frozen=True)
class Strategy:
    """Niezmienny opis strategii."""

    name: str
    description: str
    reasoning_mode: ReasoningMode = ReasoningMode.CHAIN_OF_THOUGHT
    preferred_tools: list[str] = field(default_factory=list)
    recommended_steps: int = 2
    # Kontekstowa podpowiedź dla Plannera, jak uzasadnić wybór.
    when_to_use: str = ""


class StrategyLibrary:
    """Rejestr dostępnych strategii.

    Domyślnie wstępnie wypełniony katalogiem, ale można rozszerzać
    w runtime (np. przez Supervisor w przyszłości).
    """

    def __init__(self) -> None:
        self._strategies: dict[str, Strategy] = {}
        self._register_defaults()

    def _register_defaults(self) -> None:
        defaults = [
            Strategy(
                name="direct_execution",
                description="Bezpośrednie wykonanie w jednym kroku — dla zadań trywialnych.",
                reasoning_mode=ReasoningMode.CHAIN_OF_THOUGHT,
                recommended_steps=1,
                when_to_use="Zadanie jest proste, jednowierszowe, bez zależności.",
            ),
            Strategy(
                name="decompose_and_solve",
                description="Rozbicie zadania na niezależne podzadania i ich sekwencyjne rozwiązanie.",
                reasoning_mode=ReasoningMode.CHAIN_OF_THOUGHT,
                recommended_steps=3,
                preferred_tools=["code_execution"],
                when_to_use="Zadanie wieloetapowe, ale da się je jednoznacznie rozbić.",
            ),
            Strategy(
                name="iterative_refinement",
                description="Iteracyjne dopracowywanie wyniku z weryfikacją pośrednią.",
                reasoning_mode=ReasoningMode.REFLECTION,
                recommended_steps=3,
                when_to_use="Wysoka jakość krytyczna; pierwszy wynik rzadko jest ostateczny.",
            ),
            Strategy(
                name="research_then_act",
                description="Najpierw wyszukiwanie wiedzy (pamięć/web), potem działanie.",
                reasoning_mode=ReasoningMode.REACT,
                preferred_tools=["web_search", "rag"],
                recommended_steps=4,
                when_to_use="Zadanie wymaga aktualnej wiedzy lub nieznanych faktów.",
            ),
            Strategy(
                name="tree_search",
                description="Eksploracja wielu wariantów i wybór najlepszego (ensemble).",
                reasoning_mode=ReasoningMode.TREE_OF_THOUGHTS,
                recommended_steps=4,
                when_to_use="Złożony problem z wieloma możliwymi ścieżkami rozwiązania.",
            ),
        ]
        for s in defaults:
            self.register(s)

    def register(self, strategy: Strategy) -> None:
        self._strategies[strategy.name] = strategy

    def get(self, name: str) -> Strategy | None:
        return self._strategies.get(name)

    def all(self) -> list[Strategy]:
        return list(self._strategies.values())

    def names(self) -> list[str]:
        return list(self._strategies)


__all__ = ["Strategy", "StrategyLibrary"]
