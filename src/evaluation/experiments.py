"""Structured JSONL experiment logger for reproducible PLE harness iterations."""

from __future__ import annotations

import json
import pathlib
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class ExperimentRecord:
    """Single logged harness experiment (real or clearly marked synthetic check)."""

    experiment_id: str
    kind: str  # "official_dev" | "local_protocol_test" | "ablation"
    model_api: str
    config: dict[str, Any]
    task_ids: list[str]
    metrics: dict[str, Any]
    failures: list[str] = field(default_factory=list)
    notes: str = ""
    timestamp_utc: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


def append_experiment(record: ExperimentRecord, log_path: str | pathlib.Path) -> pathlib.Path:
    """Appends an experiment record as one JSON line."""
    p = pathlib.Path(log_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(record), ensure_ascii=False) + "\n")
    return p
