"""Official PLE benchmark scoring formulas & Stage-2 Pareto frontier utilities.

Formula verified directly from google-research/ple `docs/rules.md`:
    s = 0.4 * p + 0.6 * G * O'
    O' = clip((O - O_naive) / (1 - O_naive), 0, 1)
Stage-2 qualification minimum score: 0.138.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

QUALIFICATION_THRESHOLD = 0.138


def clip(value: float, low: float = 0.0, high: float = 1.0) -> float:
    """Clamps `value` to `[low, high]`."""
    return max(low, min(high, value))


def constrained_item_score(
    constraint_fraction_p: float,
    all_hard_constraints_met: bool,
    objective_o: float,
    objective_naive: float = 0.0,
) -> float:
    """Computes exact PLE constraint-objective score for a single deliverable item."""
    p = clip(constraint_fraction_p, 0.0, 1.0)
    g = 1.0 if all_hard_constraints_met else 0.0
    if objective_naive >= 1.0:
        o_prime = 1.0 if objective_o >= 1.0 else 0.0
    else:
        o_prime = clip((objective_o - objective_naive) / (1.0 - objective_naive), 0.0, 1.0)
    return 0.4 * p + 0.6 * g * o_prime


def task_run_mean(scores: Sequence[float], total_tasks: int) -> float:
    """Mean over all tasks in the set; missing tasks score 0."""
    if total_tasks <= 0:
        raise ValueError("total_tasks must be positive.")
    return sum(clip(s, 0.0, 1.0) for s in scores) / float(total_tasks)


@dataclass(frozen=True)
class RunPoint:
    """One system's (mean_score, avg_cost_usd) evaluation point."""

    name: str
    model_api: str
    mean_score: float
    avg_cost_usd: float


def pareto_frontier(points: Sequence[RunPoint], min_score: float = QUALIFICATION_THRESHOLD) -> list[RunPoint]:
    """Returns non-dominated points meeting the Stage-2 qualification score threshold.

    Point A dominates B iff A.mean_score >= B.mean_score AND A.avg_cost_usd <= B.avg_cost_usd
    with at least one strict inequality.
    """
    eligible = [p for p in points if p.mean_score >= min_score]
    frontier: list[RunPoint] = []
    for candidate in eligible:
        dominated = any(
            (other.mean_score >= candidate.mean_score and other.avg_cost_usd <= candidate.avg_cost_usd)
            and (other.mean_score > candidate.mean_score or other.avg_cost_usd < candidate.avg_cost_usd)
            for other in eligible
            if other is not candidate
        )
        if not dominated:
            frontier.append(candidate)
    frontier.sort(key=lambda p: (-p.mean_score, p.avg_cost_usd))
    return frontier
