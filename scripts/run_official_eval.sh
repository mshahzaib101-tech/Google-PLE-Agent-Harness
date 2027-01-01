#!/usr/bin/env bash
# Turnkey official PLE evaluation runner for an authorized Ubuntu/Linux/Docker host.
# Requirements (per official google-research/ple eval/README.md):
#   - Ubuntu 22.04/24.04 x86_64 (or WSL2 under Linux home ~, never /mnt/*)
#   - 6+ CPUs (8+ recommended), 16.25+ GiB RAM (20-32 GiB recommended), 50-100+ GiB free SSD
#   - Docker daemon running
#   - `uv` installed (https://docs.astral.sh/uv/)
#   - External `local.env` file (OUTSIDE this repo) with HF_TOKEN and MODEL_PROXY_URL/KEY (or authorized API key)
#
# Usage:
#   bash scripts/run_official_eval.sh /path/to/external/local.env [options]
#
# Options:
#   --ple-dir DIR     Path for official google-research/ple clone (default: $HOME/ple-official)
#   --tasks CSV       Run only comma-separated dev task IDs (e.g., smoke-check subset first)
#   --trials N        Override parallel trial count passed to eval/run.py
#   --preflight-only  Validate host, tools, repo, and external env file, then exit (no Docker/HF downloads)
#   --skip-smoke      Pass --no-smoke to `kit check` (not recommended before final submit)
#   --help            Show this message and exit

set -euo pipefail

ENTRY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PINNED_COMMIT="40357c967e22240509792623c54ffd4a61e044d3"
ENV_FILE=""
PLE_DIR="${HOME}/ple-official"
TASKS_CSV=""
TRIALS=""
PREFLIGHT_ONLY=0
SKIP_SMOKE=0

usage() {
  sed -n '2,19p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --ple-dir)
      PLE_DIR="${2:?--ple-dir requires a directory}"
      shift 2
      ;;
    --tasks)
      TASKS_CSV="${2:?--tasks requires a comma-separated task list}"
      shift 2
      ;;
    --trials)
      TRIALS="${2:?--trials requires a positive integer}"
      shift 2
      ;;
    --preflight-only)
      PREFLIGHT_ONLY=1
      shift
      ;;
    --skip-smoke)
      SKIP_SMOKE=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    -*)
      echo "ERROR: Unknown option: $1" >&2
      usage
      exit 1
      ;;
    *)
      if [[ -z "${ENV_FILE}" ]]; then
        ENV_FILE="$1"
      else
        PLE_DIR="$1"
      fi
      shift
      ;;
  esac
done

if [[ -z "${ENV_FILE}" ]]; then
  echo "ERROR: Pass path to your external env file (NEVER inside this repo)." >&2
  usage
  exit 1
fi

echo "=== 1. Read-Only Host, Repo & Env Preflight ==="
python3 "${ENTRY_DIR}/scripts/preflight_linux_eval.py" --repo "${ENTRY_DIR}" --env-file "${ENV_FILE}"

if [[ "${PREFLIGHT_ONLY}" -eq 1 ]]; then
  echo "Preflight-only mode complete; no downloads or Docker containers were started."
  exit 0
fi

echo "=== 2. Clone & Pin Official google-research/ple (${PINNED_COMMIT}) ==="
if [[ ! -d "${PLE_DIR}/.git" ]]; then
  git clone https://github.com/google-research/ple.git "${PLE_DIR}"
fi
git -C "${PLE_DIR}" fetch origin "${PINNED_COMMIT}"
git -C "${PLE_DIR}" checkout --detach "${PINNED_COMMIT}"
cd "${PLE_DIR}"
echo "Official repo HEAD: $(git rev-parse HEAD)"

echo "=== 3. Verify / Install Harbor 0.20.0 with websockets ==="
if command -v harbor >/dev/null 2>&1 && harbor --version 2>&1 | grep -q "0.20.0"; then
  echo "Harbor 0.20.0 already installed."
else
  uv tool install harbor==0.20.0 --with websockets
fi

echo "=== 4. Official Pre-Check (validate, build, model probe, smoke, MCP, cancel) ==="
uv run python -m kit validate "${ENTRY_DIR}"
CHECK_ARGS=(python -m kit check "${ENTRY_DIR}" --env-file "${ENV_FILE}" --cancel-test)
if [[ "${SKIP_SMOKE}" -eq 1 ]]; then
  CHECK_ARGS+=(--no-smoke)
fi
uv run "${CHECK_ARGS[@]}"

echo "=== 5. Run Official Dev Evaluation & Export artifacts/ ==="
EVAL_ARGS=(python eval/run.py "${ENTRY_DIR}" --env-file "${ENV_FILE}")
if [[ -n "${TASKS_CSV}" ]]; then
  EVAL_ARGS+=(--tasks "${TASKS_CSV}")
  echo "NOTE: Running subset (--tasks ${TASKS_CSV}). Full 29-task run required before final submission."
fi
if [[ -n "${TRIALS}" ]]; then
  EVAL_ARGS+=(--trials "${TRIALS}")
fi
uv run "${EVAL_ARGS[@]}"

echo "=== 6. Validate Exported artifacts/ ==="
uv run python -m kit artifacts "${ENTRY_DIR}"

echo "=== DONE ==="
echo "Next steps:"
echo "  1. Inspect run summary and per-task scores under ${PLE_DIR}/runs/"
echo "  2. If any judge task failed, replay grading without re-running harness:"
echo "       uv run python eval/run.py --regrade <runs/run-dir> --env-file \"${ENV_FILE}\""
echo "  3. Commit harness + artifacts/ together (required for manifest.json digest match):"
echo "       git -C \"${ENTRY_DIR}\" add -A && git -C \"${ENTRY_DIR}\" commit -m \"feat: add official 29-task dev artifacts\""
echo "  4. Confirm official readiness on the committed state:"
echo "       uv run python -m kit check \"${ENTRY_DIR}\" --env-file \"${ENV_FILE}\""
echo "  5. Optional offline artifact regrade:"
echo "       uv run python eval/run.py --artifacts \"${ENTRY_DIR}\" --env-file \"${ENV_FILE}\""
echo "  6. Push to origin/main, record exact 40-char SHA, and update submitted Kaggle Writeup with REAL scores before deadline."
