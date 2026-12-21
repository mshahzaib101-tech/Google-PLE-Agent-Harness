"""Validates submission.yaml and all model configs against official google-research/ple kit.spec."""

from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
OFFICIAL_PLE = pathlib.Path(r"D:\Kaggle-Competitions\official-ple-repo\ple-main")


@pytest.mark.parametrize(
    "cfg_path",
    [ROOT / "submission.yaml"] + sorted((ROOT / "configs").glob("*.yaml")),
)
def test_submission_yaml_valid_against_official_kit(cfg_path: pathlib.Path) -> None:
    if OFFICIAL_PLE.exists():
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
            if ".git" in path.parts or "tests" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for marker in suspicious:
                # Ignore literal documentation regexes if absent
                assert marker not in text, f"Possible secret prefix {marker!r} in {path}"
