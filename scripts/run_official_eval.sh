#!/usr/bin/env bash
# Turnkey official PLE evaluation runner for a Linux / WSL2 / Cloud VM host.
# Requirements (per official google-research/ple eval/README.md):
#   - 6+ CPUs, 16.25+ GB Docker VM RAM, ~50+ GB free disk
#   - Docker daemon running
#   - `uv` installed (https://docs.astral.sh/uv/)
#   - `local.env` outside this repo containing HF_TOKEN + MODEL_PROXY_URL/KEY (or local model keys)
#
# Usage:
#   bash scripts/run_official_eval.sh /path/to/local.env [ple-repo-dir]

set -euo pipefail

ENTRY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${1:-}"
PLE_DIR="${2:-${HOME}/ple-official}"
PINNED_COMMIT="40357c967e"

if [[ -z "${ENV_FILE}" || ! -f "${ENV_FILE}" ]]; then
  echo "ERROR: Pass path to your external env file (NEVER inside this repo)."
  echo "Usage: bash scripts/run_official_eval.sh /path/to/local.env [ple-repo-dir]"
  exit 1
fi

command -v docker >/dev/null || { echo "ERROR: docker not installed/running."; exit 1; }
command -v uv >/dev/null || { echo "ERROR: uv not installed."; exit 1; }
command -v git >/dev/null || { echo "ERROR: git not installed."; exit 1; }

echo "=== 1. Clone/Verify Official google-research/ple ==="
if [[ ! -d "${PLE_DIR}" ]]; then
  git clone https://github.com/google-research/ple.git "${PLE_DIR}"
fi
cd "${PLE_DIR}"
echo "Official repo HEAD: $(git rev-parse --short HEAD) (developed against ${PINNED_COMMIT})"

echo "=== 2. Install Harbor 0.20.0 with websockets ==="
uv tool install harbor==0.20.0 --with websockets || true

echo "=== 3. Official Pre-Check (build, model probe, smoke, MCP, cancel) ==="
uv run python -m kit validate "${ENTRY_DIR}"
uv run python -m kit check "${ENTRY_DIR}" --env-file "${ENV_FILE}" --cancel-test

echo "=== 4. Run 29 Public Dev Tasks & Export Official artifacts/ ==="
uv run python eval/run.py "${ENTRY_DIR}" --env-file "${ENV_FILE}"

echo "=== 5. Verify Exported artifacts/ ==="
uv run python -m kit artifacts "${ENTRY_DIR}"

echo "=== DONE ==="
echo "Next steps:"
echo "  1. git -C \"${ENTRY_DIR}\" add -A && git -C \"${ENTRY_DIR}\" commit -m \"feat: add official 29-task dev artifacts\""
echo "  2. uv run python -m kit check \"${ENTRY_DIR}\" --env-file \"${ENV_FILE}\"   # confirm: ready to submit"
echo "  3. Record commit SHA: git -C \"${ENTRY_DIR}\" rev-parse HEAD"
echo "  4. Update reports/kaggle_writeup.md and Figures 2-3 with REAL scores before pushing & submitting."
