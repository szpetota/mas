"""Konfiguracja systemu (ładowana z YAML, walidowana Pydantic).

Centralne miejsce dla wszystkich parametrów działania systemu.
Zgodnie z wymogiem "YAML Configuration" i "Dependency Injection".
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class SystemConfig:
    """Silnie typowana konfiguracja całego systemu."""

    # Główna pętla
    max_iterations: int = 3
    acceptance_score: float = 0.75
    enable_self_improvement: bool = True
    planner_failure_threshold: int = 3

    # LLM
    llm_provider: str = "deterministic"
    llm_base_url: str = "http://localhost:11434/v1"
    llm_api_key: str = "dummy"
    llm_model: str = "local"
    llm_temperature: float = 0.2
    llm_timeout: int = 30

    # Pamięć
    memory_base_dir: str = "storage"
    retrieval_top_k: int = 5
    similarity_threshold: float = 0.15

    # Learning
    rule_promotion_count: int = 3
    min_confidence_for_rule: float = 0.6
    strategy_decay: float = 0.95

    # Logging
    log_level: str = "INFO"
    log_format: str = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"

    # Metadane
    system_name: str = "Autonomous MAS"
    version: str = "0.1.0"
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_yaml(cls, path: str | Path) -> "SystemConfig":
        """Ładuje konfigurację z pliku YAML."""
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        return cls.from_dict(data)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SystemConfig":
        """Tworzy konfigurację ze słownika (struktura zgodna z config.yaml)."""
        orch = data.get("orchestrator", {})
        llm = data.get("llm", {})
        mem = data.get("memory", {})
        learn = data.get("learning", {})
        logg = data.get("logging", {})
        syst = data.get("system", {})

        return cls(
            max_iterations=orch.get("max_iterations", 3),
            acceptance_score=orch.get("acceptance_score", 0.75),
            enable_self_improvement=orch.get("enable_self_improvement", True),
            planner_failure_threshold=orch.get("planner_failure_threshold", 3),
            llm_provider=llm.get("provider", "deterministic"),
            llm_base_url=llm.get("base_url", "http://localhost:11434/v1"),
            llm_api_key=llm.get("api_key", "dummy"),
            llm_model=llm.get("model", "local"),
            llm_temperature=llm.get("temperature", 0.2),
            llm_timeout=llm.get("timeout_seconds", 30),
            memory_base_dir=mem.get("base_dir", "storage"),
            retrieval_top_k=mem.get("retrieval_top_k", 5),
            similarity_threshold=mem.get("similarity_threshold", 0.15),
            rule_promotion_count=learn.get("rule_promotion_count", 3),
            min_confidence_for_rule=learn.get("min_confidence_for_rule", 0.6),
            strategy_decay=learn.get("strategy_decay", 0.95),
            log_level=logg.get("level", "INFO"),
            log_format=logg.get(
                "format", "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
            ),
            system_name=syst.get("name", "Autonomous MAS"),
            version=syst.get("version", "0.1.0"),
        )


__all__ = ["SystemConfig"]
