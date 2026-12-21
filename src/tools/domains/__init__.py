"""General-purpose engineering domain classifiers, calculators, and checklists.

Strictly Fair-Play compliant: detects general engineering disciplines from prompt
vocabulary only (no task-ID branching, no hard-coded answers).
"""

from __future__ import annotations

import re

from .civil import CIVIL_GUIDANCE, CIVIL_KEYWORDS
from .electrical import ELECTRICAL_GUIDANCE, ELECTRICAL_KEYWORDS
from .mechanical import MECHANICAL_GUIDANCE, MECHANICAL_KEYWORDS
from .structural import STRUCTURAL_GUIDANCE, STRUCTURAL_KEYWORDS

DOMAIN_KEYWORDS: dict[str, tuple[str, ...]] = {
    "structural": STRUCTURAL_KEYWORDS,
    "civil": CIVIL_KEYWORDS,
    "electrical": ELECTRICAL_KEYWORDS,
    "mechanical": MECHANICAL_KEYWORDS,
}

DOMAIN_GUIDANCE: dict[str, str] = {
    "structural": STRUCTURAL_GUIDANCE,
    "civil": CIVIL_GUIDANCE,
    "electrical": ELECTRICAL_GUIDANCE,
    "mechanical": MECHANICAL_GUIDANCE,
}


def detect_domains(instruction: str, min_hits: int = 2) -> list[str]:
    """Classifies general engineering discipline(s) mentioned in a task prompt."""
    text = (instruction or "").lower()
    scores: list[tuple[int, str]] = []
    for domain, keywords in DOMAIN_KEYWORDS.items():
        hits = sum(
            1 for kw in keywords if re.search(rf"\b{re.escape(kw)}\b", text)
        )
        if hits >= min_hits:
            scores.append((hits, domain))
    scores.sort(key=lambda pair: (-pair[0], pair[1]))
    return [domain for _, domain in scores]


def build_domain_guidance(domains: list[str]) -> str:
    """Returns concise engineering discipline guidance blocks for active domains."""
    if not domains:
        return ""
    blocks = [DOMAIN_GUIDANCE[d] for d in domains if d in DOMAIN_GUIDANCE]
    if not blocks:
        return ""
    disclaimer = (
        "\nNote: AI-generated engineering deliverables require review and stamping by a "
        "licensed Professional Engineer (PE/SE) before real-world construction or operation."
    )
    return "\n\n## Domain Engineering Protocol\n" + "\n\n".join(blocks) + disclaimer


__all__ = [
    "DOMAIN_GUIDANCE",
    "DOMAIN_KEYWORDS",
    "build_domain_guidance",
    "detect_domains",
]
