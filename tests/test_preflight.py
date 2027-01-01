"""Tests for the cross-platform Linux/Docker VM preflight checker."""

from __future__ import annotations

import pathlib

from scripts import preflight_linux_eval as pf


ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_preflight_repo_only_passes_on_this_repo() -> None:
    report = pf.run_preflight(ROOT, check_repo_only=True)
    assert report["ready"] is True, report["checks"]
    assert report["fail_count"] == 0
    names = {c["name"]: c["status"] for c in report["checks"]}
    assert names["required_files"] == "OK"
    assert names["repo_size"] == "OK"
    assert names["lf_endings"] == "OK"


def test_preflight_rejects_env_file_inside_repo(tmp_path: pathlib.Path) -> None:
    inside_env = ROOT / "tmp_test_inside.env"
    inside_env.write_text("HF_TOKEN=dummy_val\nMODEL_PROXY_URL=http://localhost:4000\nMODEL_PROXY_KEY=k\n", encoding="utf-8")
    try:
        checks = pf.check_env_file(ROOT, inside_env)
        statuses = {c["name"]: c["status"] for c in checks}
        assert statuses["env_file_location"] == "FAIL"
        # Ensure secret values never leak into detail strings
        joined = " ".join(c["detail"] for c in checks)
        assert "dummy_val" not in joined
    finally:
        inside_env.unlink(missing_ok=True)


def test_preflight_external_env_validation(tmp_path: pathlib.Path) -> None:
    ext_env = tmp_path / "local.env"
    ext_env.write_text(
        "HF_TOKEN=<your-huggingface-read-token>\n"
        "JUDGE_API_KEY=some_secret_value\n",
        encoding="utf-8",
    )
    checks = pf.check_env_file(ROOT, ext_env)
    statuses = {c["name"]: c["status"] for c in checks}
    assert statuses["env_file_location"] == "OK"
    assert statuses["env_huggingface_token"] == "FAIL"
    assert statuses["env_model"] == "FAIL"
    assert statuses["env_judge"] == "FAIL"
    joined = " ".join(c["detail"] for c in checks)
    assert "some_secret_value" not in joined


def test_preflight_external_env_passes_with_proxy(tmp_path: pathlib.Path) -> None:
    ext_env = tmp_path / "local.env"
    ext_env.write_text(
        "HF_TOKEN=token_not_placeholder\n"
        "MODEL_PROXY_URL=http://localhost:4000\n"
        "MODEL_PROXY_KEY=proxy_not_placeholder\n",
        encoding="utf-8",
    )
    checks = pf.check_env_file(ROOT, ext_env)
    statuses = {c["name"]: c["status"] for c in checks}
    assert statuses["env_file_location"] == "OK"
    assert statuses["env_huggingface_token"] == "OK"
    assert statuses["env_model"] == "OK"
    assert statuses["env_judge"] == "OK"
