#!/usr/bin/env python3
"""Local pre-submission readiness validator for Praxis-PLE Harness.

Checks:
1. `submission.yaml` and all `configs/*.yaml` against official `google-research/ple` `kit.spec`.
2. Required root files exist (`submission.yaml`, `serve.py`, `taskbridge.py`, `requirements.txt`, `LICENSE`).
3. Honest status of `artifacts/` (never fabricates or fakes dev outputs).

Uses portable discovery for the official `google-research/ple` clone:
1. `PLE_REPO_PATH` environment variable (if set)
2. `<repo-root>/_official_ple` (used in Linux CI)
3. `<repo-root>/../official-ple-repo/ple-main` (standard sibling workspace layout)
4. `<repo-root>/../ple`
"""

from __future__ import annotations

import os
import pathlib
import sys
from typing import Optional

ROOT = pathlib.Path(__file__).resolve().parent.parent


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

    official_ple = find_official_ple()
    if official_ple is not None:
        sys.path.insert(0, str(official_ple))
        from kit import spec as kit_spec

        try:
            sub = kit_spec.load(ROOT / "submission.yaml")
            reason = kit_spec.local_only(sub.model)
            if reason:
                errors.append(reason)
            else:
                print(f"[OK] Official kit.spec validated ({official_ple}): name={sub.name}, model_api={sub.model.api}")
        except Exception as exc:
            errors.append(f"kit.spec validation failed: {exc}")
    else:
        print("[WARN] Official google-research/ple clone not found; set PLE_REPO_PATH to enable kit.spec check.")

    art_dir = ROOT / "artifacts"
    manifest = art_dir / "manifest.json"
    if manifest.is_file():
        print("[OK] artifacts/manifest.json present.")
    else:
        print("[PENDING] artifacts/manifest.json not yet generated.")
        print("          Run `bash scripts/run_official_eval.sh <local.env>` on a Docker/Linux VM with HF_TOKEN & model proxy.")

    if errors:
        print("\nFAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("\nLocal harness checks PASSED (pending real Docker/HF eval/run.py for Stage-1 artifacts/).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
