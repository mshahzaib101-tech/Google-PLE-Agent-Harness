"""Tests for the 12-model registry, fixed pricing tiers, and client quirk guards."""

from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.models.client import mark_prompt_cache, strip_inline_think, to_responses_input
from src.models.registry import (
    GOOGLE_CLOUD_MODELS,
    estimate_cost_usd,
    get_model_spec,
    recommended_effort,
)


def test_all_twelve_official_models_registered() -> None:
    assert len(GOOGLE_CLOUD_MODELS) == 12
    expected = {
        "gemini-4-argon",
        "gemini-4-carbon",
        "gemini-4-neon",
        "gemini-4-hydrogen",
        "gemini-helium",
        "gemini-3.8-flash",
        "gemini-3.1-pro-preview",
        "claude-opus-5-5",
        "gpt-oss-120b",
        "glm-5.2",
        "gemma-4-26b",
        "llama-4-maverick",
    }
    assert set(GOOGLE_CLOUD_MODELS.keys()) == expected


def test_gemini_effort_guard_matches_official_commit_40357c967e() -> None:
    # Per official docs/models.md (commit 40357c967e, 2026-12-22):
    # - Argon/Carbon map max/xhigh -> high (Argon reasons less at MAX than HIGH)
    # - Neon/Hydrogen/Helium accept xhigh and map max -> xhigh
    assert recommended_effort("gemini-4-argon", "max") == "high"
    assert recommended_effort("gemini-4-argon", "xhigh") == "high"
    assert recommended_effort("gemini-4-carbon", "xhigh") == "high"
    assert recommended_effort("gemini-4-hydrogen", "max") == "xhigh"
    assert recommended_effort("gemini-4-hydrogen") == "xhigh"
    assert recommended_effort("gemini-4-neon") == "xhigh"
    assert recommended_effort("gemini-helium", "max") == "xhigh"
    assert recommended_effort("gemini-helium") == "xhigh"
    assert recommended_effort("gemini-4-argon") == "high"
    assert recommended_effort("claude-opus-5-5") == "max"
    assert recommended_effort("glm-5.2") == "max"
    assert recommended_effort("llama-4-maverick") is None


def test_fixed_competition_pricing_calculations() -> None:
    # Hydrogen: $1.50 in, $7.50 out, $0.075 cached per 1M tokens
    cost = estimate_cost_usd(
        "google-cloud/gemini-4-hydrogen",
        input_tokens=1_000_000,
        output_tokens=100_000,
        cached_read_tokens=600_000,
    )
    expected = (400_000 * 1.50 + 600_000 * 0.075 + 100_000 * 7.50) / 1_000_000
    assert math.isclose(cost, expected, rel_tol=1e-6)

    # Gemini 3.1 Pro Preview >200K pricing tier ($4/$18/$0.40)
    low_tier = estimate_cost_usd("gemini-3.1-pro-preview", 150_000, 10_000, 0, prompt_context_tokens=150_000)
    high_tier = estimate_cost_usd("gemini-3.1-pro-preview", 250_000, 10_000, 0, prompt_context_tokens=250_000)
    assert high_tier > low_tier * 1.8

    # gpt-oss-120b has no cached discount listed
    oss_cost = estimate_cost_usd("gpt-oss-120b", 1_000_000, 1_000_000, 500_000)
    assert math.isclose(oss_cost, 0.09 + 0.36, rel_tol=1e-6)


import math


def test_claude_cache_breakpoints_applied_without_mutating_history() -> None:
    msgs = [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "old"},
        {"role": "assistant", "content": "reply"},
        {"role": "user", "content": "newest"},
    ]
    marked = mark_prompt_cache(msgs, enabled=True)
    assert isinstance(marked[0]["content"], list)
    assert marked[0]["content"][0]["cache_control"] == {"type": "ephemeral"}
    assert marked[1]["content"] == "old"
    assert isinstance(marked[-1]["content"], list)
    # Original list untouched
    assert isinstance(msgs[0]["content"], str)


def test_strip_inline_think_and_responses_conversion() -> None:
    assert strip_inline_think("<think>hidden chain</think>Final answer.") == "Final answer."
    items = to_responses_input(
        [
            {"role": "system", "content": "s"},
            {
                "role": "assistant",
                "content": "checking",
                "tool_calls": [{"id": "c1", "function": {"name": "bash", "arguments": "{}"}}],
            },
            {"role": "tool", "tool_call_id": "c1", "content": "ok"},
        ]
    )
    assert items[0]["role"] == "system"
    assert items[1]["role"] == "assistant"
    assert items[2]["type"] == "function_call"
    assert items[3]["type"] == "function_call_output"


def test_model_spec_fallback_for_custom_local_models() -> None:
    spec = get_model_spec("custom-llama-local")
    assert spec.model_id == "custom-llama-local"
    assert spec.input_per_1m == 0.0
