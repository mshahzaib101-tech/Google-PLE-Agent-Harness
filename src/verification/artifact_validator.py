"""Format & integrity validator for engineering deliverable files."""

from __future__ import annotations

import ast
import pathlib
import zipfile
from dataclasses import dataclass


@dataclass(frozen=True)
class ValidationIssue:
    """Single validation finding on a deliverable artifact."""

    severity: str  # "error" | "warning"
    path: str
    message: str


def validate_local_file(file_path: str | pathlib.Path) -> list[ValidationIssue]:
    """Validates existence, non-emptiness, and format integrity of a deliverable file."""
    p = pathlib.Path(file_path)
    issues: list[ValidationIssue] = []

    if not p.exists():
        return [ValidationIssue("error", str(p), "File does not exist.")]
    if p.is_symlink():
        return [ValidationIssue("error", str(p), "Deliverable must be a regular file, not a symlink.")]
    if not p.is_file():
        return [ValidationIssue("error", str(p), "Path is not a regular file.")]

    size = p.stat().st_size
    if size == 0:
        return [ValidationIssue("error", str(p), "File is empty (0 bytes).")]

    suffix = p.suffix.lower()
    head = p.read_bytes()[:4096]

    if suffix == ".py":
        try:
            source = p.read_text(encoding="utf-8")
            ast.parse(source, filename=str(p))
        except (UnicodeDecodeError, SyntaxError) as exc:
            issues.append(ValidationIssue("error", str(p), f"Invalid Python syntax: {exc}"))
    elif suffix in (".zip", ".xlsx", ".docx", ".pptx"):
        if not zipfile.is_zipfile(p):
            issues.append(ValidationIssue("error", str(p), f"Invalid OOXML/ZIP archive for {suffix}."))
        else:
            try:
                with zipfile.ZipFile(p, "r") as zf:
                    bad = zf.testzip()
                    if bad is not None:
                        issues.append(ValidationIssue("error", str(p), f"Corrupt ZIP member: {bad}"))
                    if len(zf.namelist()) == 0:
                        issues.append(ValidationIssue("error", str(p), "ZIP archive contains 0 entries."))
            except zipfile.BadZipFile as exc:
                issues.append(ValidationIssue("error", str(p), f"Bad ZIP file: {exc}"))
    elif suffix == ".pdf":
        if not head.startswith(b"%PDF-"):
            issues.append(ValidationIssue("error", str(p), "Missing %PDF- header."))
    elif suffix == ".ifc":
        text_head = head.decode("utf-8", "ignore")
        if "ISO-10303-21;" not in text_head:
            issues.append(ValidationIssue("error", str(p), "Missing STEP ISO-10303-21 header in IFC file."))
        tail = p.read_bytes()[-512:].decode("utf-8", "ignore")
        if "END-ISO-10303-21;" not in tail:
            issues.append(ValidationIssue("error", str(p), "Missing END-ISO-10303-21 footer in IFC file."))
    elif suffix == ".json":
        import json

        try:
            json.loads(p.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            issues.append(ValidationIssue("error", str(p), f"Invalid JSON: {exc}"))

    return issues
