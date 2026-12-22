"""Registry of the 12 Google-sponsored PLE models and fixed competition pricing.

Synced against official google-research/ple commit 40357c967e (2026-12-22):
12 Google-sponsored models including `google-cloud/gemini-helium` and `xhigh`
reasoning effort support for Neon, Hydrogen, and Helium.
Pricing rates (USD per 1M tokens) reflect the official Kaggle competition
"Model Pricing Clarification" table (with Gemini Helium reflecting published
Google API pricing until confirmed on the pinned Kaggle thread).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class ModelSpec:
    """Metadata, limits, quirks, and fixed pricing for a foundation model."""

    model_id: str
    display_name: str
    family: str
    input_per_1m: float
    output_per_1m: float
    cached_input_per_1m: Optional[float]
    context_window: int
    default_compact_tokens: int
    default_max_output: int
    default_reasoning_effort: str
    requires_explicit_cache_marks: bool = False
    supports_reasoning_effort: bool = True
    supports_xhigh: bool = False
    use_responses_api: bool = False
    high_tier_threshold: Optional[int] = None
    high_tier_input_per_1m: Optional[float] = None
    high_tier_output_per_1m: Optional[float] = None
    high_tier_cached_per_1m: Optional[float] = None
    notes: str = ""

    @property
    def api_id(self) -> str:
        """Full competition `model_api` identifier."""
        return f"google-cloud/{self.model_id}"


# Verified official 12 Google-sponsored models (google-research/ple kit/models.py
# commit 40357c967e + Kaggle Overview & Staff "Model Pricing Clarification" post).
GOOGLE_CLOUD_MODELS: dict[str, ModelSpec] = {
    "gemini-4-argon": ModelSpec(
        model_id="gemini-4-argon",
        display_name="Gemini 4 Argon",
        family="gemini",
        input_per_1m=4.00,
        output_per_1m=20.00,
        cached_input_per_1m=0.20,
        context_window=1_048_576,
        default_compact_tokens=200_000,
        default_max_output=32_000,
        default_reasoning_effort="high",
        notes="Max reasoning via reasoning_effort='high' (never pass thinkingBudget).",
    ),
    "gemini-4-carbon": ModelSpec(
        model_id="gemini-4-carbon",
        display_name="Gemini 4 Carbon",
        family="gemini",
        input_per_1m=4.00,
        output_per_1m=20.00,
        cached_input_per_1m=0.20,
        context_window=1_048_576,
        default_compact_tokens=200_000,
        default_max_output=32_000,
        default_reasoning_effort="high",
        notes="Added post-launch; frontier Gemini 4 reasoning tier.",
    ),
    "gemini-4-neon": ModelSpec(
        model_id="gemini-4-neon",
        display_name="Gemini 4 Neon",
        family="gemini",
        input_per_1m=3.00,
        output_per_1m=15.00,
        cached_input_per_1m=0.15,
        context_window=1_048_576,
        default_compact_tokens=200_000,
        default_max_output=32_000,
        default_reasoning_effort="xhigh",
        supports_xhigh=True,
        notes="Added post-launch; supports low/medium/high/xhigh (never thinkingBudget).",
    ),
    "gemini-4-hydrogen": ModelSpec(
        model_id="gemini-4-hydrogen",
        display_name="Gemini 4 Hydrogen",
        family="gemini",
        input_per_1m=1.50,
        output_per_1m=7.50,
        cached_input_per_1m=0.075,
        context_window=1_048_576,
        default_compact_tokens=180_000,
        default_max_output=32_000,
        default_reasoning_effort="xhigh",
        supports_xhigh=True,
        notes="Default target; strong Pareto balance, supports low/medium/high/xhigh (never thinkingBudget).",
    ),
    "gemini-helium": ModelSpec(
        model_id="gemini-helium",
        display_name="Gemini Helium",
        family="gemini",
        input_per_1m=1.50,
        output_per_1m=7.50,
        cached_input_per_1m=0.075,
        context_window=1_048_576,
        default_compact_tokens=180_000,
        default_max_output=32_000,
        default_reasoning_effort="xhigh",
        supports_xhigh=True,
        notes="Added 2026-12-22; accepts minimal/low/medium/high/xhigh (never thinkingBudget). Confirm fixed Kaggle rate on pinned thread.",
    ),
    "gemini-3.8-flash": ModelSpec(
        model_id="gemini-3.8-flash",
        display_name="Gemini 3.8 Flash",
        family="gemini",
        input_per_1m=1.50,
        output_per_1m=7.50,
        cached_input_per_1m=0.15,
        context_window=1_048_576,
        default_compact_tokens=180_000,
        default_max_output=32_000,
        default_reasoning_effort="high",
        notes="Fast Gemini model with automatic prefix caching.",
    ),
    "gemini-3.1-pro-preview": ModelSpec(
        model_id="gemini-3.1-pro-preview",
        display_name="Gemini 3.1 Pro (preview)",
        family="gemini",
        input_per_1m=2.00,
        output_per_1m=12.00,
        cached_input_per_1m=0.20,
        context_window=1_048_576,
        default_compact_tokens=160_000,
        default_max_output=32_000,
        default_reasoning_effort="high",
        high_tier_threshold=200_000,
        high_tier_input_per_1m=4.00,
        high_tier_output_per_1m=18.00,
        high_tier_cached_per_1m=0.40,
        notes="Keep prompts below 200K tokens to stay in the lower pricing tier!",
    ),
    "claude-opus-5-5": ModelSpec(
        model_id="claude-opus-5-5",
        display_name="Claude Opus 5.5",
        family="claude",
        input_per_1m=4.00,
        output_per_1m=20.00,
        cached_input_per_1m=0.20,
        context_window=200_000,
        default_compact_tokens=140_000,
        default_max_output=32_000,
        default_reasoning_effort="max",
        requires_explicit_cache_marks=True,
        notes="Requires explicit ephemeral cache_control; never send temperature/top_p/top_k.",
    ),
    "glm-5.2": ModelSpec(
        model_id="glm-5.2",
        display_name="GLM 5.2",
        family="glm",
        input_per_1m=1.40,
        output_per_1m=4.40,
        cached_input_per_1m=0.14,
        context_window=200_000,
        default_compact_tokens=140_000,
        default_max_output=32_000,
        default_reasoning_effort="max",
        notes="Open-weight GLM frontier model; competitive cost tier.",
    ),
    "llama-4-maverick": ModelSpec(
        model_id="llama-4-maverick",
        display_name="Llama 4 Maverick 17B 128E",
        family="llama",
        input_per_1m=0.35,
        output_per_1m=1.15,
        cached_input_per_1m=None,
        context_window=256_000,
        default_compact_tokens=160_000,
        default_max_output=16_000,
        default_reasoning_effort="high",
        supports_reasoning_effort=False,
        notes="MoE open-weight model; low-cost tier, no cached discount listed.",
    ),
    "gemma-4-26b": ModelSpec(
        model_id="gemma-4-26b",
        display_name="Gemma 4 26B A4B",
        family="gemma",
        input_per_1m=0.15,
        output_per_1m=0.60,
        cached_input_per_1m=0.015,
        context_window=131_072,
        default_compact_tokens=90_000,
        default_max_output=16_000,
        default_reasoning_effort="high",
        notes="Ultra-low-cost open-weight model; strong Pareto anchor.",
    ),
    "gpt-oss-120b": ModelSpec(
        model_id="gpt-oss-120b",
        display_name="gpt-oss 120B",
        family="gpt-oss",
        input_per_1m=0.09,
        output_per_1m=0.36,
        cached_input_per_1m=None,
        context_window=131_072,
        default_compact_tokens=90_000,
        default_max_output=16_000,
        default_reasoning_effort="high",
        notes="Lowest-cost Google-sponsored model (44x cheaper than Argon/Carbon/Opus).",
    ),
}


def get_model_spec(model_name: str) -> ModelSpec:
    """Returns a `ModelSpec` for a known model ID or a safe generic fallback."""
    clean = model_name.strip().removeprefix("google-cloud/")
    if clean in GOOGLE_CLOUD_MODELS:
        return GOOGLE_CLOUD_MODELS[clean]
    lower = clean.lower()
    if lower.startswith("gpt-6"):
        return ModelSpec(
            model_id=clean,
            display_name=clean,
            family="gpt-6",
            input_per_1m=0.0,
            output_per_1m=0.0,
            cached_input_per_1m=None,
            context_window=200_000,
            default_compact_tokens=150_000,
            default_max_output=64_000,
            default_reasoning_effort="max",
            use_responses_api=True,
            notes="Local-only GPT-6 model using Responses API.",
        )
    is_claude = "claude" in lower
    is_max = any(tag in lower for tag in ("claude", "glm", "deepseek-v4", "gpt-6"))
    return ModelSpec(
        model_id=clean,
        display_name=clean,
        family="claude" if is_claude else ("gemini" if "gemini" in lower else "openai-compatible"),
        input_per_1m=0.0,
        output_per_1m=0.0,
        cached_input_per_1m=None,
        context_window=131_072,
        default_compact_tokens=90_000,
        default_max_output=16_000,
        default_reasoning_effort="max" if is_max else "high",
        requires_explicit_cache_marks=is_claude,
        notes="Custom/local model (not eligible for Stage 2 submission).",
    )


def recommended_effort(model_name: str, override: Optional[str] = None) -> Optional[str]:
    """Selects safe maximum reasoning effort per official docs/models.md (commit 40357c967e).

    - Gemini 4 Neon, Gemini 4 Hydrogen, and Gemini Helium accept `xhigh` (map `max` -> `xhigh`).
    - Gemini 4 Argon, Carbon, and older Gemini models cap at `high` (map `max`/`xhigh` -> `high`,
      since Argon reasons less at `MAX` than `HIGH`).
    """
    spec = get_model_spec(model_name)
    if override:
        ov = override.strip().lower()
        if spec.family == "gemini":
            if spec.supports_xhigh and ov == "max":
                return "xhigh"
            if not spec.supports_xhigh and ov in ("max", "xhigh"):
                return "high"
        return ov
    if not spec.supports_reasoning_effort:
        return None
    return spec.default_reasoning_effort


def estimate_cost_usd(
    model_name: str,
    input_tokens: int,
    output_tokens: int,
    cached_read_tokens: int = 0,
    prompt_context_tokens: Optional[int] = None,
) -> float:
    """Computes fixed competition Pareto cost in USD for one model call.

    Handles `cached_read_tokens` and `gemini-3.1-pro-preview`'s >200K pricing tier.
    """
    spec = get_model_spec(model_name)
    ctx = prompt_context_tokens if prompt_context_tokens is not None else input_tokens
    if spec.high_tier_threshold and ctx > spec.high_tier_threshold:
        in_rate = spec.high_tier_input_per_1m or spec.input_per_1m
        out_rate = spec.high_tier_output_per_1m or spec.output_per_1m
        cache_rate = (
            spec.high_tier_cached_per_1m
            if spec.high_tier_cached_per_1m is not None
            else (spec.cached_input_per_1m if spec.cached_input_per_1m is not None else in_rate)
        )
    else:
        in_rate = spec.input_per_1m
        out_rate = spec.output_per_1m
        cache_rate = spec.cached_input_per_1m if spec.cached_input_per_1m is not None else in_rate

    cached = max(0, min(cached_read_tokens, input_tokens))
    billable_uncached = max(0, input_tokens - cached)
    cost = (
        billable_uncached * in_rate
        + cached * cache_rate
        + max(0, output_tokens) * out_rate
    ) / 1_000_000.0
    return round(cost, 8)
