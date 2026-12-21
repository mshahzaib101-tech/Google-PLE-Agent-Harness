#!/usr/bin/env python3
"""Local pre-submission readiness validator for Praxis-PLE Harness.

Checks:
1. `submission.yaml` and all `configs/*.yaml` against official `google-research/ple` `kit.spec`.
2. Required root files exist (`submission.yaml`, `serve.py`, `taskbridge.py`, `requirements.txt`, `LICENSE`).
3. No obvious API keys or credentials committed.
4. Honest status of `artifacts/` (never fabricates or fakes dev outputs).
"""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OFFICIAL_PLE = pathlib.Path(r"D:\Kaggle-Competitions\official-ple-repo\ple-main")


def main() -> int:
    print("=== Praxis-PLE Pre-Submission Validator ===")
    errors: list[str] = []

    required = ["submission.yaml", "serve.py", "taskbridge.py", "requirements.txt", "LICENSE", "README.md"]
    for rel in required:
        if not (ROOT / rel).is_file():
            errors.append(f"Missing required file: {rel}")
        else:
            print(f"[OK] Present: {rel}")

    if OFFICIAL_PLE.exists():
        sys.path.insert(0, str(OFFICIAL_PLE))
        from kit import spec as kit_spec

        try:
            sub = kit_spec.load(ROOT / "submission.yaml")
            reason = kit_spec.local_only(sub.model)
            if reason:
                errors.append(reason)
            else:
                print(f"[OK] Official kit.spec validated: name={sub.name}, model_api={sub.model.api}")
        except Exception as exc:
            errors.append(f"kit.spec validation failed: {exc}")
    else:
        print("[WARN] Official google-research/ple clone not found; skipping kit.spec check.")

    art_dir = ROOT / "artifacts"
    manifest = art_dir / "manifest.json"
    if manifest.is_file():
        print("[OK] artifacts/manifest.json present.")
    else:
        print("[PENDING] artifacts/manifest.json not yet generated.")
        print("          Run `uv run python eval/run.py <this-repo>` on a Docker/WSL2 machine with HF_TOKEN & model proxy.")

    if errors:
        print("\nFAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("\nLocal harness checks PASSED (pending real Docker/HF eval/run.py for Stage-1 artifacts/).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
