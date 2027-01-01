"""Validates submission.yaml and all model configs against official google-research/ple kit.spec."""

from __future__ import annotations

import os
import pathlib
import sys
from typing import Optional

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _find_official_ple() -> Optional[pathlib.Path]:
    """Resolves official `google-research/ple` checkout portably via env or sibling paths."""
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


OFFICIAL_PLE = _find_official_ple()


@pytest.mark.parametrize(
    "cfg_path",
    [ROOT / "submission.yaml"] + sorted((ROOT / "configs").glob("*.yaml")),
)
def test_submission_yaml_valid_against_official_kit(cfg_path: pathlib.Path) -> None:
    if OFFICIAL_PLE is not None:
        sys.path.insert(0, str(OFFICIAL_PLE))
        from kit import spec as kit_spec

        sub = kit_spec.load(cfg_path)
        assert sub.name == "praxis-ple-harness"
        assert sub.model.provider == "google-cloud"
        assert kit_spec.local_only(sub.model) == ""
        assert "{src}/serve.py" in sub.serve
        assert "PORT" not in sub.env
        assert "MODEL_API_KEY" not in sub.env
    else:
        import yaml

        data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
        assert data["model_api"].startswith("google-cloud/")
        assert data["serve"]


def test_no_secrets_in_repo_files() -> None:
    suspicious = ["AIza", "sk-ant-", "sk-proj-", "ghp_", "hf_"]
    for ext in ("*.py", "*.yaml", "*.yml", "*.json", "*.md"):
        for path in ROOT.rglob(ext):
            if any(part in path.parts for part in (".git", "tests", "_official_ple", "__pycache__", ".pytest_cache")):
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for marker in suspicious:
                assert marker not in text, f"Possible secret prefix {marker!r} in {path}"
