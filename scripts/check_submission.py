#!/usr/bin/env python3
"""Local pre-submission readiness validator for Praxis-PLE Harness.

Checks:
1. Required root files exist (`submission.yaml`, `serve.py`, `taskbridge.py`, `requirements.txt`, `LICENSE`, `README.md`).
2. `submission.yaml` and all `configs/*.yaml` profiles against official `google-research/ple` `kit.spec`.
3. Repository hygiene (LF line endings on runtime/config/shell files, no symlinks, size < 1 GiB).
4. Honest status of `artifacts/` (checks `manifest.json` JSON shape if present; never fabricates dev outputs).

Uses portable discovery for the official `google-research/ple` clone:
1. `PLE_REPO_PATH` environment variable (if set)
2. `<repo-root>/_official_ple` (used in Linux CI)
3. `<repo-root>/../official-ple-repo/ple-main` (standard sibling workspace layout)
4. `<repo-root>/../ple`
"""

from __future__ import annotations

import json
import os
import pathlib
import sys
from typing import Optional

ROOT = pathlib.Path(__file__).resolve().parent.parent
MAX_REPO_BYTES = 1024 * 1024 * 1024
LF_SUFFIXES = {".py", ".sh", ".yaml", ".yml"}
IGNORED_PARTS = {".git", "_official_ple", "__pycache__", ".pytest_cache", ".venv", "venv"}


def find_official_ple() -> Optional[pathlib.Path]:
    """Locates an official `google-research/ple` checkout portably without hardcoded drives."""
    candidates: list[pathlib.Path] = []
    env_path = os.environ.get("PLE_REPO_PATH")
    if env_path:
        candidates.append(pathlib.Path(env_path))
    candidates.extend(
        [
            ROOT / "_official_ple",
            ROOT.parent / "official-ple-repo" / "ple-main",
            ROOT.parent / "ple",
        ]
    )
    for cand in candidates:
        if (cand / "kit" / "spec.py").is_file():
            return cand
    return None


def main() -> int:
    print("=== Praxis-PLE Pre-Submission Validator ===")
    errors: list[str] = []

    required = ["submission.yaml", "serve.py", "taskbridge.py", "requirements.txt", "LICENSE", "README.md"]
    for rel in required:
        if not (ROOT / rel).is_file():
            errors.append(f"Missing required file: {rel}")
        else:
            print(f"[OK] Present: {rel}")

    # Hygiene checks (LF endings, symlinks, repo size)
    crlf_files: list[str] = []
    symlinks: list[str] = []
    total_bytes = 0
    for p in ROOT.rglob("*"):
        if any(part in IGNORED_PARTS for part in p.parts):
            continue
        if p.is_symlink():
            symlinks.append(str(p.relative_to(ROOT)))
            continue
        if p.is_file():
            total_bytes += p.stat().st_size
            if p.suffix in LF_SUFFIXES and b"\r\n" in p.read_bytes():
                crlf_files.append(str(p.relative_to(ROOT)))

    if crlf_files:
        errors.append(f"CRLF endings detected: {', '.join(crlf_files[:5])}")
    else:
        print("[OK] LF line endings verified on .py/.sh/.yaml/.yml")

    if symlinks:
        print(f"[WARN] Symlinks present: {', '.join(symlinks[:5])}")

    size_mb = total_bytes / (1024 * 1024)
    if total_bytes > MAX_REPO_BYTES:
        errors.append(f"Repo size {size_mb:.1f} MiB exceeds official 1 GiB limit")
    else:
        print(f"[OK] Repo size: {size_mb:.2f} MiB (limit: 1024 MiB)")

    official_ple = find_official_ple()
    if official_ple is not None:
        sys.path.insert(0, str(official_ple))
        from kit import spec as kit_spec

        cfg_paths = [ROOT / "submission.yaml"] + sorted((ROOT / "configs").glob("*.yaml"))
        for cfg in cfg_paths:
            try:
                sub = kit_spec.load(cfg)
                reason = kit_spec.local_only(sub.model)
                if reason:
                    errors.append(f"{cfg.name}: {reason}")
                else:
                    label = "submission.yaml" if cfg == ROOT / "submission.yaml" else f"configs/{cfg.name}"
                    print(f"[OK] kit.spec validated {label}: name={sub.name}, model_api={sub.model.api}")
            except Exception as exc:
                errors.append(f"kit.spec validation failed for {cfg.name}: {exc}")
    else:
        print("[WARN] Official google-research/ple clone not found; set PLE_REPO_PATH to enable kit.spec check.")

    art_dir = ROOT / "artifacts"
    manifest = art_dir / "manifest.json"
    if manifest.is_file():
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
            task_count = len(data.get("tasks", {})) if isinstance(data, dict) else 0
            print(f"[OK] artifacts/manifest.json present (format={data.get('format')}, tasks={task_count}).")
        except Exception as exc:
            errors.append(f"Invalid artifacts/manifest.json: {exc}")
    else:
        print("[PENDING] artifacts/manifest.json not yet generated.")
        print("          See docs/LINUX_VM_EVAL_GUIDE.md or run:")
        print("          bash scripts/run_official_eval.sh /path/to/external/local.env")

    if errors:
        print("\nFAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("\nLocal harness checks PASSED (pending real Docker/HF eval/run.py for Stage-1 artifacts/).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
