import os
from unittest.mock import patch

import config


SAMPLE_YAML = """\
scoring:
  thresholds:
    high_min: 11
    medium_min: 7
  dimensions:
    career_path:
      description: "DevOps, MLOps, SRE"
    life_fit:
      description: "remote work"
    curiosity:
      description: "novel ideas"
"""


@patch.dict(os.environ, {
    "ANTHROPIC_API_KEY": "sk-test",
    "THINKING_VAULT_PATH": "/vault/thinking",
    "PROJECTS_PATH": "/vault/projects",
})
def test_load_config_returns_thresholds(tmp_path):
    p = tmp_path / "scoring.yaml"
    p.write_text(SAMPLE_YAML)
    cfg = config.load_config(str(p))
    assert cfg["thresholds"]["high_min"] == 11
    assert cfg["thresholds"]["medium_min"] == 7


@patch.dict(os.environ, {
    "ANTHROPIC_API_KEY": "sk-test",
    "THINKING_VAULT_PATH": "/vault/thinking",
    "PROJECTS_PATH": "/vault/projects",
})
def test_load_config_returns_dimension_descriptions(tmp_path):
    p = tmp_path / "scoring.yaml"
    p.write_text(SAMPLE_YAML)
    cfg = config.load_config(str(p))
    assert "DevOps" in cfg["dimensions"]["career_path"]["description"]
    assert "remote work" in cfg["dimensions"]["life_fit"]["description"]


@patch.dict(os.environ, {
    "ANTHROPIC_API_KEY": "sk-test",
    "THINKING_VAULT_PATH": "/vault/thinking",
    "PROJECTS_PATH": "/vault/projects",
})
def test_load_config_reads_env_vars(tmp_path):
    p = tmp_path / "scoring.yaml"
    p.write_text(SAMPLE_YAML)
    cfg = config.load_config(str(p))
    assert cfg["anthropic_api_key"] == "sk-test"
    assert cfg["thinking_vault_path"] == "/vault/thinking"
    assert cfg["projects_path"] == "/vault/projects"
