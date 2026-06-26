"""Klient LLM kompatybilny z OpenAI API (async httpx).

Działa z dowolnym serwerem kompatybilnym z OpenAI:
- Groq (https://console.groq.com — free tier, ~30 req/min)
- Ollama lokalny (http://localhost:11434/v1)
- OpenRouter, LM Studio, Together AI, itd.

Zero zależności od `openai` SDK — sam httpx, wystarczy.
Używa tylko endpointu /chat/completions.
"""
from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import dataclass
from typing import Any

from .client import LLMClient, LLMResponse

logger = logging.getLogger(__name__)


@dataclass
class OpenAILikeConfig:
    """Konfiguracja połączenia do serwera OpenAI-compatible."""

    base_url: str = "https://api.groq.com/openai/v1"
    api_key: str = ""
    model: str = "llama-3.1-8b-instant"
    temperature: float = 0.2
    max_tokens: int = 2048
    timeout_seconds: float = 30.0

    # Darmowe alternatywy:
    # Groq:  base_url="https://api.groq.com/openai/v1"  model="llama-3.1-8b-instant"
    # Ollama: base_url="http://localhost:11434/v1"     model="llama3.1"        api_key="ollama"


def config_from_env() -> OpenAILikeConfig:
    """Czyta konfigurację ze zmiennych środowiskowych (opcjonalne)."""
    return OpenAILikeConfig(
        base_url=os.getenv("MAS_LLM_BASE_URL", "https://api.groq.com/openai/v1"),
        api_key=os.getenv("MAS_LLM_API_KEY", ""),
        model=os.getenv("MAS_LLM_MODEL", "llama-3.1-8b-instant"),
        temperature=float(os.getenv("MAS_LLM_TEMPERATURE", "0.2")),
        max_tokens=int(os.getenv("MAS_LLM_MAX_TOKENS", "2048")),
    )


class OpenAILikeClient(LLMClient):
    """Asynchroniczny klient LLM kompatybilny z OpenAI API.

    Używa:
        - Groq free tier (rejestracja na https://console.groq.com)
        - Ollama lokalnie (bez API key)
        - Dowolnego OpenAI-compatible endpointu

    Instalacja zależności:
        pip install httpx
    """

    def __init__(self, config: OpenAILikeConfig | None = None) -> None:
        self.config = config or config_from_env()
        self._client: Any = None

    def _ensure_client(self) -> Any:
        """Lazy import — httpx nie jest potrzebny, gdy używamy deterministycznego LLM."""
        if self._client is None:
            import httpx

            headers = {"Content-Type": "application/json"}
            if self.config.api_key:
                headers["Authorization"] = f"Bearer {self.config.api_key}"

            self._client = httpx.AsyncClient(
                base_url=self.config.base_url,
                headers=headers,
                timeout=self.config.timeout_seconds,
            )
        return self._client

    async def complete(self, prompt: str, *, system: str = "", temperature: float = 0.2) -> LLMResponse:
        start = time.perf_counter()

        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        body: dict[str, Any] = {
            "model": self.config.model,
            "messages": messages,
            "temperature": temperature or self.config.temperature,
            "max_tokens": self.config.max_tokens,
        }

        client = self._ensure_client()
        resp = await client.post("/chat/completions", json=body)
        latency = (time.perf_counter() - start) * 1000

        if resp.status_code != 200:
            error_text = resp.text[:500]
            logger.error("LLM API error %d: %s", resp.status_code, error_text)
            raise RuntimeError(f"LLM API zwrócił {resp.status_code}: {error_text}")

        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})

        logger.debug(
            "LLM %s: %d tok -> %d tok (%.0fms)",
            self.config.model,
            usage.get("prompt_tokens", 0),
            usage.get("completion_tokens", 0),
            latency,
        )

        return LLMResponse(
            text=content,
            model=self.config.model,
            usage={
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
            },
            latency_ms=latency,
            raw=data,
        )

    async def close(self) -> None:
        """Zamyka połączenie HTTP (wywołać przy wyłączaniu systemu)."""
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self) -> "OpenAILikeClient":
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.close()

    @property
    def provider_info(self) -> str:
        return f"{self.config.base_url} model={self.config.model}"
