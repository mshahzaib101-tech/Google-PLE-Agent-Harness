"""In-memory Engineering State Ledger surviving long-horizon context compaction.

Forces disciplined bookkeeping of deliverables, hard constraints, verified
calculations, unit systems, and assumptions without polluting task deliverables.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class DeliverableItem:
    """One required output artifact extracted from the task prompt."""

    path: str
    fmt: str
    status: str = "pending"  # pending | draft | verified
    notes: str = ""


@dataclass
class ConstraintEntry:
    """One hard or soft engineering constraint tracked for the G-gate."""

    constraint_id: str
    description: str
    hard: bool = True
    status: str = "unchecked"  # unchecked | pass | fail
    evidence: str = ""


@dataclass
class EngineeringLedger:
    """Persistent task ledger maintained by the harness across compaction cycles."""

    domains: list[str] = field(default_factory=list)
    deliverables: dict[str, DeliverableItem] = field(default_factory=dict)
    constraints: dict[str, ConstraintEntry] = field(default_factory=dict)
    calculations: dict[str, str] = field(default_factory=dict)
    assumptions: list[str] = field(default_factory=list)

    def upsert_deliverable(self, path: str, fmt: str = "", status: str = "pending", notes: str = "") -> str:
        item = DeliverableItem(path=path, fmt=fmt, status=status, notes=notes)
        self.deliverables[path] = item
        return f"Recorded deliverable {path} [{status}]"

    def upsert_constraint(
        self,
        constraint_id: str,
        description: str,
        hard: bool = True,
        status: str = "unchecked",
        evidence: str = "",
    ) -> str:
        self.constraints[constraint_id] = ConstraintEntry(
            constraint_id=constraint_id,
            description=description,
            hard=bool(hard),
            status=status,
            evidence=evidence,
        )
        return f"Recorded constraint {constraint_id} (hard={bool(hard)}, status={status})"

    def record_calculation(self, name: str, value_with_units: str) -> str:
        self.calculations[name] = value_with_units
        return f"Recorded calculation {name} = {value_with_units}"

    def add_assumption(self, assumption: str) -> str:
        if assumption and assumption not in self.assumptions:
            self.assumptions.append(assumption)
        return f"Recorded assumption ({len(self.assumptions)} total)"

    def hard_gate_failures(self) -> list[ConstraintEntry]:
        return [c for c in self.constraints.values() if c.hard and c.status != "pass"]

    def render_markdown(self) -> str:
        """Compact summary injected into system/compaction context."""
        lines = ["### Engineering State Ledger"]
        if self.domains:
            lines.append(f"- Detected discipline(s): {', '.join(self.domains)}")
        if self.deliverables:
            lines.append("- Deliverables:")
            for d in self.deliverables.values():
                lines.append(f"  - [{d.status}] `{d.path}` ({d.fmt}) {d.notes}".rstrip())
        if self.constraints:
            lines.append("- Constraints:")
            for c in self.constraints.values():
                kind = "HARD" if c.hard else "soft"
                lines.append(f"  - [{kind}:{c.status}] {c.constraint_id}: {c.description}")
        if self.calculations:
            lines.append("- Verified Calculations:")
            for k, v in self.calculations.items():
                lines.append(f"  - {k}: {v}")
        if self.assumptions:
            lines.append("- Assumptions:")
            for a in self.assumptions[-15:]:
                lines.append(f"  - {a}")
        if len(lines) == 1:
            return "### Engineering State Ledger\n(empty — populate deliverables and hard constraints early)"
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "domains": self.domains,
            "deliverables": {k: asdict(v) for k, v in self.deliverables.items()},
            "constraints": {k: asdict(v) for k, v in self.constraints.items()},
            "calculations": dict(self.calculations),
            "assumptions": list(self.assumptions),
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)


LEDGER_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "ledger_update",
            "description": (
                "Record a deliverable, hard/soft engineering constraint, verified calculation "
                "(with units!), or assumption into the persistent harness ledger that survives "
                "context compaction."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "kind": {
                        "type": "string",
                        "enum": ["deliverable", "constraint", "calculation", "assumption"],
                    },
                    "key": {"type": "string", "description": "File path, constraint ID, or calc name."},
                    "value": {"type": "string", "description": "Description, value with units, or text."},
                    "fmt": {"type": "string", "description": "File format for deliverables."},
                    "status": {
                        "type": "string",
                        "enum": ["pending", "draft", "verified", "unchecked", "pass", "fail"],
                    },
                    "hard": {"type": "boolean", "description": "True if safety/feasibility hard gate."},
                    "evidence": {"type": "string", "description": "Verification command/output evidence."},
                },
                "required": ["kind", "key", "value"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ledger_read",
            "description": "Read the current Engineering State Ledger summary.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
]
