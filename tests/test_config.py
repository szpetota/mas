"""Testy konfiguracji."""
from __future__ import annotations

from pathlib import Path

from mas.api import SystemConfig


def test_default_config():
    cfg = SystemConfig()
    assert cfg.max_iterations >= 1
    assert 0.0 <= cfg.acceptance_score <= 1.0
    assert cfg.llm_provider in {"deterministic", "openai-like"}


def test_config_from_yaml(tmp_path: Path):
    yaml_text = """
system:
  name: "Test MAS"
orchestrator:
  max_iterations: 5
  acceptance_score: 0.8
  planner_failure_threshold: 2
llm:
  provider: "deterministic"
  model: "test-model"
memory:
  base_dir: "store"
  retrieval_top_k: 7
learning:
  rule_promotion_count: 2
logging:
  level: "DEBUG"
"""
    path = tmp_path / "config.yaml"
    path.write_text(yaml_text, encoding="utf-8")

    cfg = SystemConfig.from_yaml(path)
    assert cfg.max_iterations == 5
    assert cfg.acceptance_score == 0.8
    assert cfg.planner_failure_threshold == 2
    assert cfg.llm_model == "test-model"
    assert cfg.retrieval_top_k == 7
    assert cfg.rule_promotion_count == 2
    assert cfg.log_level == "DEBUG"


def test_config_from_dict_partial():
    cfg = SystemConfig.from_dict({"orchestrator": {"max_iterations": 9}})
    assert cfg.max_iterations == 9
    # Brakujące wartości dostają defaulty.
    assert cfg.acceptance_score == 0.75
