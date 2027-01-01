#!/usr/bin/env python3
"""Cross-platform preflight checker for official PLE 29-task Linux/Docker evaluation.

Verifies host capacity, tooling, repository integrity, external env-file safety,
and artifact readiness *without* printing secret values, modifying files, or
starting expensive downloads/containers.

Usage:
    python3 scripts/preflight_linux_eval.py
    python3 scripts/preflight_linux_eval.py --env-file /path/to/external/local.env
    python3 scripts/preflight_linux_eval.py --check-repo-only --json
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import platform
import re
import shutil
import subprocess
import sys
from typing import Any, Optional

ROOT = pathlib.Path(__file__).resolve().parent.parent

MIN_CPUS = 6
REC_CPUS = 8
MIN_RAM_GB = 16.25
REC_RAM_GB = 20.0
MIN_DISK_GB = 50.0
REC_DISK_GB = 100.0
MAX_REPO_BYTES = 1024 * 1024 * 1024  # 1 GiB official limit
EXPECTED_HARBOR_VERSION = "0.20.0"

LF_SUFFIXES = {".py", ".sh", ".yaml", ".yml"}
IGNORED_PARTS = {".git", "_official_ple", "__pycache__", ".pytest_cache", ".venv", "venv"}
REQUIRED_FILES = ("submission.yaml", "serve.py", "taskbridge.py", "requirements.txt", "LICENSE", "README.md")
MODEL_KEY_VARS = (
    "MODEL_PROXY_URL",
    "MODEL_PROXY_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "MODEL_API_KEY",
    "MODEL_BASE_URL",
)
PLACEHOLDER_RE = re.compile(r"^\s*(<.*>|YOUR_.*|CHANGE_ME.*|REPLACE_.*|xxx+|example.*)\s*$", re.IGNORECASE)


def _check(status: str, name: str, detail: str) -> dict[str, str]:
    return {"status": status, "name": name, "detail": detail}


def _detect_ram_gb() -> Optional[float]:
    """Reads total physical RAM in GiB using stdlib only."""
    try:
        if sys.platform.startswith("linux"):
            meminfo = pathlib.Path("/proc/meminfo").read_text(encoding="utf-8")
            m = re.search(r"^MemTotal:\s+(\d+)\s+kB", meminfo, flags=re.MULTILINE)
            if m:
                return int(m.group(1)) / (1024 * 1024)
        elif sys.platform == "win32":
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return stat.ullTotalPhys / (1024**3)
        elif sys.platform == "darwin":
            out = subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True, timeout=5).strip()
            return int(out) / (1024**3)
    except Exception:
        return None
    return None


def _run_cmd(args: list[str], timeout: int = 8) -> tuple[int, str]:
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
        out = (proc.stdout or proc.stderr or "").strip()
        return proc.returncode, out
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as exc:
        return 127, str(exc)


def parse_env_keys(env_path: pathlib.Path) -> dict[str, str]:
    """Parses NAME=value lines without logging values; returns key -> raw value."""
    parsed: dict[str, str] = {}
    for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        key = k.strip()
        val = v.strip().strip('"').strip("'")
        if key:
            parsed[key] = val
    return parsed


def _is_real_value(val: Optional[str]) -> bool:
    if not val:
        return False
    return not bool(PLACEHOLDER_RE.match(val))


def check_repo(repo_dir: pathlib.Path) -> list[dict[str, str]]:
    checks: list[dict[str, str]] = []
    missing = [rel for rel in REQUIRED_FILES if not (repo_dir / rel).is_file()]
    if missing:
        checks.append(_check("FAIL", "required_files", f"Missing: {', '.join(missing)}"))
    else:
        checks.append(_check("OK", "required_files", f"All {len(REQUIRED_FILES)} required root files present"))

    # Check working tree + .git size (< 1 GiB official limit includes .git history)
    total_bytes = 0
    crlf_files: list[str] = []
    symlinks: list[str] = []
    for p in repo_dir.rglob("*"):
        if p.is_file() and "_official_ple" not in p.parts:
            try:
                total_bytes += p.stat().st_size
            except OSError:
                pass
        if any(part in IGNORED_PARTS for part in p.parts):
            continue
        if p.is_symlink():
            symlinks.append(str(p.relative_to(repo_dir)))
            continue
        if p.is_file() and p.suffix in LF_SUFFIXES:
            if b"\r\n" in p.read_bytes():
                crlf_files.append(str(p.relative_to(repo_dir)))

    size_mb = total_bytes / (1024 * 1024)
    if total_bytes > MAX_REPO_BYTES:
        checks.append(_check("FAIL", "repo_size", f"{size_mb:.1f} MiB (incl. .git) exceeds 1 GiB limit"))
    else:
        checks.append(_check("OK", "repo_size", f"{size_mb:.2f} MiB incl. .git (limit: 1024 MiB)"))

    if crlf_files:
        checks.append(_check("FAIL", "lf_endings", f"CRLF found in: {', '.join(crlf_files[:5])}"))
    else:
        checks.append(_check("OK", "lf_endings", "All .py/.sh/.yaml/.yml files use LF endings"))

    if symlinks:
        checks.append(_check("WARN", "symlinks", f"Found {len(symlinks)} symlink(s): {', '.join(symlinks[:5])}"))
    else:
        checks.append(_check("OK", "symlinks", "No symlinks in source tree"))

    manifest = repo_dir / "artifacts" / "manifest.json"
    if manifest.is_file():
        checks.append(_check("OK", "artifacts", "artifacts/manifest.json present (run `kit artifacts` to verify)"))
    else:
        checks.append(_check("WARN", "artifacts", "artifacts/manifest.json not yet generated (pending official eval/run.py)"))

    # Check git core.symlinks & clean repo safety if git exists
    if shutil.which("git") and (repo_dir / ".git").exists():
        rc, out = _run_cmd(["git", "-C", str(repo_dir), "config", "--get", "core.symlinks"])
        if rc == 0 and out.strip().lower() == "false":
            checks.append(
                _check(
                    "WARN",
                    "git_symlinks",
                    "core.symlinks=false (official `kit check` on Linux/WSL refuses this; clone natively on Linux under ~)",
                )
            )
        else:
            checks.append(_check("OK", "git_symlinks", f"core.symlinks={out.strip() or 'default (true on Linux)'}"))

    return checks


def check_host(repo_dir: pathlib.Path) -> list[dict[str, str]]:
    checks: list[dict[str, str]] = []
    sys_name = platform.system()
    machine = platform.machine()
    if sys_name != "Linux":
        checks.append(_check("FAIL", "os", f"Detected {sys_name} ({machine}); official kit/eval requires Linux (or WSL2)"))
    else:
        if str(repo_dir.resolve()).startswith("/mnt/"):
            checks.append(_check("FAIL", "wsl_path", f"Repo is on {repo_dir}; move under Linux home (~), not /mnt/*"))
        else:
            checks.append(_check("OK", "os", f"Linux ({machine}) at {repo_dir}"))
        if machine not in {"x86_64", "amd64"}:
            checks.append(_check("WARN", "arch", f"Non-x86_64 ({machine}); amd64 emulation slows timed verifiers"))

    cpus = os.cpu_count() or 0
    if cpus < MIN_CPUS:
        checks.append(_check("FAIL", "cpu", f"{cpus} logical CPUs (minimum {MIN_CPUS}, recommended {REC_CPUS}+)"))
    elif cpus < REC_CPUS:
        checks.append(_check("WARN", "cpu", f"{cpus} logical CPUs (meets min {MIN_CPUS}, {REC_CPUS}+ recommended)"))
    else:
        checks.append(_check("OK", "cpu", f"{cpus} logical CPUs"))

    ram_gb = _detect_ram_gb()
    if ram_gb is None:
        checks.append(_check("WARN", "ram", "Unable to detect system RAM"))
    elif ram_gb < MIN_RAM_GB:
        checks.append(_check("FAIL", "ram", f"{ram_gb:.2f} GiB RAM (minimum {MIN_RAM_GB} GiB, recommended {REC_RAM_GB:.0f}+ GiB)"))
    elif ram_gb < REC_RAM_GB:
        checks.append(_check("WARN", "ram", f"{ram_gb:.2f} GiB RAM (meets min {MIN_RAM_GB} GiB, {REC_RAM_GB:.0f}+ GiB recommended)"))
    else:
        checks.append(_check("OK", "ram", f"{ram_gb:.2f} GiB RAM"))

    free_gb = shutil.disk_usage(repo_dir).free / (1024**3)
    if free_gb < MIN_DISK_GB:
        checks.append(_check("FAIL", "disk", f"{free_gb:.1f} GiB free (minimum {MIN_DISK_GB:.0f} GiB, recommended {REC_DISK_GB:.0f}+ GiB)"))
    elif free_gb < REC_DISK_GB:
        checks.append(_check("WARN", "disk", f"{free_gb:.1f} GiB free (meets min {MIN_DISK_GB:.0f} GiB; 12 MCP world images need ~17 GB each)"))
    else:
        checks.append(_check("OK", "disk", f"{free_gb:.1f} GiB free"))

    # Tooling checks
    for tool in ("git", "uv", "docker"):
        if shutil.which(tool):
            rc, out = _run_cmd([tool, "--version"])
            first = (out.splitlines()[0] if out else "installed").strip()
            checks.append(_check("OK", f"tool_{tool}", first))
        else:
            checks.append(_check("FAIL", f"tool_{tool}", f"`{tool}` not installed or not in PATH"))

    if shutil.which("docker"):
        rc, out = _run_cmd(["docker", "info", "--format", "{{.ServerVersion}}"], timeout=10)
        if rc == 0 and out:
            checks.append(_check("OK", "docker_daemon", f"Docker daemon reachable (server {out.splitlines()[0]})"))
        else:
            checks.append(_check("FAIL", "docker_daemon", "Docker CLI found, but daemon is not reachable"))

    if shutil.which("harbor"):
        rc, out = _run_cmd(["harbor", "--version"])
        ver = out.splitlines()[0].strip() if out else "unknown"
        if EXPECTED_HARBOR_VERSION in ver:
            checks.append(_check("OK", "tool_harbor", ver))
        else:
            checks.append(_check("WARN", "tool_harbor", f"Detected `{ver}`; official kit requires {EXPECTED_HARBOR_VERSION}"))
    else:
        checks.append(
            _check(
                "WARN",
                "tool_harbor",
                f"`harbor` not installed yet (run: uv tool install harbor=={EXPECTED_HARBOR_VERSION} --with websockets)",
            )
        )

    return checks


def check_env_file(repo_dir: pathlib.Path, env_file: Optional[pathlib.Path]) -> list[dict[str, str]]:
    checks: list[dict[str, str]] = []
    if env_file is None:
        token_present = _is_real_value(os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN"))
        model_set = any(_is_real_value(os.environ.get(k)) for k in MODEL_KEY_VARS)
        if not token_present:
            checks.append(_check("FAIL", "env_huggingface_token", "No --env-file provided and HF_TOKEN not set in environment"))
        else:
            checks.append(_check("OK", "env_huggingface_token", "HF_TOKEN present in environment (value hidden)"))
        if not model_set:
            checks.append(_check("FAIL", "env_model", "No model proxy or API key variables set (value hidden)"))
        else:
            checks.append(_check("OK", "env_model", "At least one model endpoint/key variable present (value hidden)"))
        return checks

    resolved_env = env_file.resolve()
    resolved_repo = repo_dir.resolve()
    if resolved_env == resolved_repo or resolved_repo in resolved_env.parents:
        checks.append(
            _check("FAIL", "env_file_location", f"{resolved_env} is INSIDE the submission repo; move it outside!")
        )
    else:
        checks.append(_check("OK", "env_file_location", f"External env file: {resolved_env}"))

    if not resolved_env.is_file():
        checks.append(_check("FAIL", "env_file_exists", f"Not found: {resolved_env}"))
        return checks

    data = parse_env_keys(resolved_env)
    token_ok = _is_real_value(data.get("HF_TOKEN") or data.get("HUGGING_FACE_HUB_TOKEN"))
    proxy_ok = _is_real_value(data.get("MODEL_PROXY_URL")) and _is_real_value(data.get("MODEL_PROXY_KEY"))
    alt_key_ok = any(
        _is_real_value(data.get(k))
        for k in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "MODEL_API_KEY")
    )
    judge_url = data.get("JUDGE_BASE_URL")
    judge_key = data.get("JUDGE_API_KEY")

    checks.append(
        _check("OK", "env_huggingface_token", "HF_TOKEN set (non-placeholder, value hidden)")
        if token_ok
        else _check("FAIL", "env_huggingface_token", "HF_TOKEN missing or still a placeholder")
    )
    if proxy_ok:
        checks.append(_check("OK", "env_model", "MODEL_PROXY_URL & MODEL_PROXY_KEY set (values hidden)"))
    elif alt_key_ok:
        checks.append(
            _check("OK", "env_model", "API key present for local dev run (values hidden; verify model_api policy)")
        )
    else:
        checks.append(
            _check("FAIL", "env_model", "Set MODEL_PROXY_URL+MODEL_PROXY_KEY or an authorized model API key")
        )

    # Guard from eval/README.md: JUDGE_API_KEY without JUDGE_BASE_URL stops eval/run.py
    if _is_real_value(judge_key) and not _is_real_value(judge_url):
        checks.append(_check("FAIL", "env_judge", "JUDGE_API_KEY is set without JUDGE_BASE_URL (eval/run.py will abort)"))
    elif _is_real_value(judge_url) and _is_real_value(judge_key):
        checks.append(_check("OK", "env_judge", "JUDGE_BASE_URL & JUDGE_API_KEY set (values hidden)"))
    else:
        checks.append(_check("OK", "env_judge", "Using default judge fallback (MODEL_PROXY_URL or entry model)"))

    if sys.platform != "win32":
        mode = resolved_env.stat().st_mode & 0o777
        if mode & 0o077:
            checks.append(
                _check("WARN", "env_file_perms", f"Permissions {oct(mode)} are group/world readable; run chmod 600 {resolved_env}")
            )
        else:
            checks.append(_check("OK", "env_file_perms", f"Secure permissions ({oct(mode)})"))

    return checks


def run_preflight(
    repo_dir: pathlib.Path,
    env_file: Optional[pathlib.Path] = None,
    check_repo_only: bool = False,
) -> dict[str, Any]:
    checks = check_repo(repo_dir)
    if not check_repo_only:
        checks.extend(check_host(repo_dir))
        checks.extend(check_env_file(repo_dir, env_file))
    fails = sum(1 for c in checks if c["status"] == "FAIL")
    warns = sum(1 for c in checks if c["status"] == "WARN")
    return {
        "repo": str(repo_dir),
        "ready": fails == 0,
        "fail_count": fails,
        "warn_count": warns,
        "checks": checks,
    }


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Read-only preflight check for official PLE evaluation.")
    ap.add_argument("--repo", type=pathlib.Path, default=ROOT, help="Harness repository root (default: this repo)")
    ap.add_argument("--env-file", type=pathlib.Path, default=None, help="External local.env path (outside repo)")
    ap.add_argument("--check-repo-only", action="store_true", help="Only validate repository structure/LF/symlinks")
    ap.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    args = ap.parse_args(argv)

    report = run_preflight(args.repo.resolve(), args.env_file, check_repo_only=args.check_repo_only)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        mode = "Repo-Only" if args.check_repo_only else "Full Linux/Docker VM"
        print(f"=== Praxis-PLE Preflight Check ({mode}) ===")
        for item in report["checks"]:
            print(f"[{item['status']:<4}] {item['name']}: {item['detail']}")
        verdict = "READY" if report["ready"] else "BLOCKED"
        print(f"\nPreflight verdict: {verdict} ({report['fail_count']} fail, {report['warn_count']} warn)")
        if not report["ready"]:
            print("See docs/LINUX_VM_EVAL_GUIDE.md for exact setup instructions.")
    return 0 if report["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
