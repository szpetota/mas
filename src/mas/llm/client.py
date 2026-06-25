"""Klient LLM — abstrakcja + deterministyczna implementacja off-line.

Architektura pozwala podpiąć dowolny backend (OpenAI, Anthropic, lokalny
serwer kompatybilny z OpenAI) bez zmian w agentach — wszystkie agenty zależą
od protokołu `LLMClient.complete`, a nie od konkretnej implementacji.

W tej wersji dostarczamy `DeterministicLLMClient`, który:
- działa bez sieci / bez kluczy API,
- daje przewidywalne, testowane odpowiedzi,
- potrafi wykonać proste zadania (kalkulacje, transformacje tekstu),
- wystawia strukturę `LLMResponse` z metadanymi do logowania.

Dzięki temu cały system można uruchomić, testować i demonstrować natychmiast.
"""
from __future__ import annotations

import ast
import json
import logging
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from .eval import safe_eval_expression

logger = logging.getLogger(__name__)


@dataclass
class LLMResponse:
    """Standaryzowana odpowiedź LLM."""

    text: str
    model: str = "deterministic"
    usage: dict[str, int] = field(default_factory=dict)
    latency_ms: float = 0.0
    raw: Any = None

    def extract_json(self) -> Any:
        """Próbuje wyciągnąć JSON z odpowiedzi (nawet z otoczką tekstu)."""
        match = re.search(r"\{.*\}|\[.*\]", self.text, re.DOTALL)
        if not match:
            raise ValueError("Brak JSON w odpowiedzi.")
        return json.loads(match.group(0))


class LLMClient(ABC):
    """Protokół klienta LLM używany przez wszystkie agenty."""

    @abstractmethod
    async def complete(self, prompt: str, *, system: str = "", temperature: float = 0.2) -> LLMResponse:
        raise NotImplementedError


class DeterministicLLMClient(LLMClient):
    """Regułowy "LLM" działający off-line.

    Rozpoznaje kilka wzorców zadań i generuje sensowne odpowiedzi:
    - obliczenia arytmetyczne,
    - proste transformacje tekstu (uppercase, reverse, word count),
    - dla pozostałych zwraca echo + strukturę gotową do parsowania.

    To umożliwia testowanie całej pętli Planner→Worker→Verifier bez API.
    """

    def __init__(self, model: str = "deterministic") -> None:
        self.model = model

    async def complete(self, prompt: str, *, system: str = "", temperature: float = 0.2) -> LLMResponse:
        start = time.perf_counter()
        text = self._generate(prompt, system)
        latency = (time.perf_counter() - start) * 1000
        return LLMResponse(
            text=text,
            model=self.model,
            usage={"prompt_tokens": len(prompt.split()), "completion_tokens": len(text.split())},
            latency_ms=latency,
        )

    def _generate(self, prompt: str, system: str) -> str:
        lowered = prompt.lower()

        # 1) Obliczenia arytmetyczne.
        arith = re.search(r"oblicz[:\s]+([0-9+\-*/().\s]+)", lowered) or re.search(
            r"calculate[:\s]+([0-9+\-*/().\s]+)", lowered
        )
        if arith:
            value = safe_eval_expression(arith.group(1).strip().rstrip("."))
            return json.dumps({"result": value, "kind": "arithmetic"})

        # 2) Liczenie słów.
        wc = re.search(r"ile słów|word count|policz słowa", lowered)
        if wc:
            # ostatnie zdanie w prompcie jako analizaowany tekst
            target = prompt.strip().split("\n")[-1]
            words = len(target.split())
            return json.dumps({"result": words, "kind": "word_count"})

        # 3) Transformacje tekstu.
        if "uppercase" in lowered or "wielkie litery" in lowered:
            target = prompt.strip().split("\n")[-1]
            return json.dumps({"result": target.upper(), "kind": "uppercase"})
        if "reverse" in lowered or "odwróć" in lowered:
            target = prompt.strip().split("\n")[-1]
            return json.dumps({"result": target[::-1], "kind": "reverse"})

        # 4) Echo — dla dowolnego innego promptu zwróć ustrukturyzowaną odpowiedź.
        return json.dumps(
            {
                "result": prompt.strip().split("\n")[-1][:200],
                "kind": "echo",
                "note": "DeterministicLLMClient — podmień na realny LLM dla pełnych możliwości.",
            },
            ensure_ascii=False,
        )


class StubLLMClient(LLMClient):
    """Klient zwracający z góry ustalone odpowiedzi (do testów jednostkowych)."""

    def __init__(self, responses: list[str] | None = None) -> None:
        self._responses = list(responses or [])
        self.calls: list[str] = []

    async def complete(self, prompt: str, *, system: str = "", temperature: float = 0.2) -> LLMResponse:
        self.calls.append(prompt)
        text = self._responses.pop(0) if self._responses else '{"result": null, "kind": "stub"}'
        return LLMResponse(text=text, model="stub")


__all__ = ["LLMClient", "LLMResponse", "DeterministicLLMClient", "StubLLMClient"]
