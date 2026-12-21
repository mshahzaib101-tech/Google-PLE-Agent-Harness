"""Hard-gate evaluator aligned with PLE's `s = 0.4*p + 0.6*G*O'` scoring model."""

from __future__ import annotations

from dataclasses import dataclass, field

from ..tools.ledger import EngineeringLedger


@dataclass
class GateReport:
    """Summary of hard-gate compliance and pending deliverables."""

    all_hard_gates_pass: bool
    hard_total: int
    hard_passed: int
    pending_deliverables: list[str] = field(default_factory=list)
    failed_constraints: list[str] = field(default_factory=list)

    @property
    def score_cap(self) -> float:
        """Under PLE scoring, failing any hard constraint caps item score at 0.4."""
        return 1.0 if self.all_hard_gates_pass else 0.4

    def to_prompt_feedback(self) -> str:
        """Formats actionable feedback lines for the Worker fix round."""
        if self.all_hard_gates_pass and not self.pending_deliverables:
            return "PASS"
        lines: list[str] = []
        idx = 1
        for path in self.pending_deliverables:
            lines.append(f"{idx}. Deliverable not yet verified: `{path}` — generate and re-open to verify.")
            idx += 1
        for item in self.failed_constraints:
            lines.append(f"{idx}. Hard constraint gate not passed: {item}")
            idx += 1
        return "\n".join(lines)


def evaluate_ledger_gates(ledger: EngineeringLedger) -> GateReport:
    """Evaluates deliverable completeness and hard-constraint pass status from the ledger."""
    hard = [c for c in ledger.constraints.values() if c.hard]
    passed = [c for c in hard if c.status == "pass"]
    failed = [
        f"{c.constraint_id} ({c.status}): {c.description}"
        for c in hard
        if c.status != "pass"
    ]
    pending = [
        d.path for d in ledger.deliverables.values() if d.status != "verified"
    ]
    return GateReport(
        all_hard_gates_pass=(len(failed) == 0),
        hard_total=len(hard),
        hard_passed=len(passed),
        pending_deliverables=pending,
        failed_constraints=failed,
    )
