import os
from unittest.mock import patch, MagicMock

import pytest

from processor import build_prompt, call_claude, route


SAMPLE_CONFIG = {
    "thresholds": {"high_min": 11, "medium_min": 7},
    "dimensions": {
        "career_path": {"description": "DevOps, MLOps, SRE"},
        "life_fit": {"description": "remote work"},
        "curiosity": {"description": "novel ideas"},
    },
    "anthropic_api_key": "sk-test",
    "thinking_vault_path": "/vault/thinking",
    "projects_path": "/vault/projects",
}


def test_build_prompt_injects_dimension_descriptions():
    prompt = build_prompt(SAMPLE_CONFIG, "Test Title", "https://example.com", "content")
    assert "DevOps, MLOps, SRE" in prompt
    assert "remote work" in prompt
    assert "novel ideas" in prompt
    assert "Test Title" in prompt


def test_build_prompt_truncates_content_to_4000_chars():
    long_content = "x" * 5000
    prompt = build_prompt(SAMPLE_CONFIG, "T", "https://x.com", long_content)
    assert "x" * 4000 in prompt
    assert "x" * 4001 not in prompt


def test_build_prompt_handles_none_content():
    prompt = build_prompt(SAMPLE_CONFIG, "T", "https://x.com", None)
    assert "Content:" in prompt


@patch("processor.anthropic.Anthropic")
def test_call_claude_returns_tool_input(mock_anthropic_class):
    mock_client = MagicMock()
    mock_anthropic_class.return_value = mock_client

    mock_block = MagicMock()
    mock_block.type = "tool_use"
    mock_block.input = {
        "summary": "Summary text",
        "key_insights": ["insight1"],
        "tags": ["devops"],
        "career_score": 4,
        "life_fit_score": 3,
        "curiosity_score": 5,
        "output_type": "thinking_vault",
        "reasoning": "Highly relevant",
    }
    mock_client.messages.create.return_value.content = [mock_block]

    result = call_claude(SAMPLE_CONFIG, "Title", "https://example.com", "content")

    assert result["career_score"] == 4
    assert result["output_type"] == "thinking_vault"
    mock_client.messages.create.assert_called_once()


@patch("processor.anthropic.Anthropic")
def test_call_claude_uses_haiku_model(mock_anthropic_class):
    mock_client = MagicMock()
    mock_anthropic_class.return_value = mock_client

    mock_block = MagicMock()
    mock_block.type = "tool_use"
    mock_block.input = {
        "summary": "s", "key_insights": [], "tags": [],
        "career_score": 1, "life_fit_score": 1, "curiosity_score": 1,
        "output_type": "thinking_vault", "reasoning": "r",
    }
    mock_client.messages.create.return_value.content = [mock_block]

    call_claude(SAMPLE_CONFIG, "T", "https://x.com", "c")

    call_kwargs = mock_client.messages.create.call_args[1]
    assert call_kwargs["model"] == "claude-haiku-4-5-20251001"


@patch("processor.anthropic.Anthropic")
def test_call_claude_raises_if_no_tool_use_block(mock_anthropic_class):
    mock_client = MagicMock()
    mock_anthropic_class.return_value = mock_client

    mock_block = MagicMock()
    mock_block.type = "text"
    mock_client.messages.create.return_value.content = [mock_block]

    with pytest.raises(ValueError, match="No tool_use block"):
        call_claude(SAMPLE_CONFIG, "T", "https://x.com", "content")


def test_route_high_priority_thinking_vault():
    assert route(SAMPLE_CONFIG, "thinking_vault", 12) == "thinking_vault"


def test_route_high_priority_projects():
    assert route(SAMPLE_CONFIG, "projects", 11) == "projects"


def test_route_medium_priority():
    assert route(SAMPLE_CONFIG, "thinking_vault", 9) == "medium"


def test_route_low_priority():
    assert route(SAMPLE_CONFIG, "thinking_vault", 5) == "ignore"


def test_route_boundary_exactly_high_min():
    assert route(SAMPLE_CONFIG, "projects", 11) == "projects"


def test_route_boundary_one_below_high_min():
    assert route(SAMPLE_CONFIG, "thinking_vault", 10) == "medium"
