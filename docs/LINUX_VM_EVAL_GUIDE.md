# Ubuntu / Linux VM Evaluation Guide — Praxis-PLE (Official 29-Task Dev Set)

This step-by-step guide walks you through running the **official `google-research/ple` 29-task dev evaluation** and generating genuine `artifacts/` for Stage 1 before the competition deadline (**January 5, 2027, 11:59 PM UTC** / **January 6, 2027, 4:59 AM GMT+5**).

> **Safety & Integrity Note:** Never commit API keys, Hugging Face tokens, or `local.env` files into Git. Never fabricate `artifacts/` or scores. AI-generated engineering deliverables are **not certified** and must be reviewed and stamped by a licensed Professional Engineer before real-world use.

---

## 1. Why a Linux VM Is Required (Hardware Minimums)

Per the official [`eval/README.md`](https://github.com/google-research/ple/blob/40357c967e22240509792623c54ffd4a61e044d3/eval/README.md), running the dev set requires:

| Resource | Official Minimum | Recommended |
|---|---:|---:|
| **OS** | Linux x86_64 (or WSL2 under `~`, **not** `/mnt/c`) | Ubuntu 22.04 / 24.04 LTS x86_64 |
| **CPU** | 6 cores (2–4 task + 2 serve/egress) | 8+ vCPUs |
| **RAM** | 16.25 GiB | 20–32 GiB |
| **Disk** | ~10 GB base + ~17 GB per MCP world image (12 MCP tasks) | 100–250 GB free SSD |
| **Time** | Up to 6 hours per task (most finish faster) | Run in `tmux` or `screen` |

*Any authorized Linux workstation, university server, free-tier/grant credit VM, or cloud VM meeting these specs works.*

---

## 2. One-Time Authorizations You Must Complete Yourself

1. **Hugging Face Gated Dataset Access:**
   - Sign in at [huggingface.co/datasets/google/physical-engineerings-last-exam](https://huggingface.co/datasets/google/physical-engineerings-last-exam).
   - Accept the dataset terms.
   - Create a **Read** access token at [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens) (`HF_TOKEN`).
2. **Model & Judge Credentials (choose one option):**
   - **Option A — Official `google-cloud/<id>` proxy (recommended for full parity):** A Google Cloud project with Vertex AI enabled and `gcloud auth application-default login`, serving models via `kit/model_proxy/start.sh`.
   - **Option B — Commercial API / OpenAI-compatible endpoint (for dev `artifacts/`):** An authorized API key (`GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, or `OPENAI_API_KEY`) for local dev evaluation. Per host guidance, disclose the dev model used in the Kaggle Writeup while keeping `submission.yaml` on `google-cloud/gemini-4-hydrogen` for Stage 2.
   - **Option C — Self-hosted open-weight model:** An OpenAI-compatible server listening on `0.0.0.0` (so Docker containers can reach it via the bridge IP).

---

## 3. Install Base Tools on Ubuntu 22.04 / 24.04

```bash
# 1. System basics + tmux (so long evals survive SSH disconnects)
sudo apt-get update && sudo apt-get install -y git curl tmux python3

# 2. Docker Engine (follow official Docker instructions if preferred)
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"
# Log out and back in (or run `newgrp docker`) so `docker info` works without sudo.

# 3. Install uv (fast Python & tool manager)
curl -LsSf https://astral.sh/uv/install.sh | sh
source "$HOME/.local/bin/env"

# 4. Install Harbor 0.20.0 with websockets (exact version required by eval/run.py)
uv tool install harbor==0.20.0 --with websockets
```

Verify Docker works without `sudo`:

```bash
docker info --format '{{.ServerVersion}}'
harbor --version
```

---

## 4. Clone the Repo & Create an External `local.env`

Keep `local.env` **outside** the Git repository so secrets can never be committed accidentally.

```bash
cd ~
git clone https://github.com/mshahzaib101-tech/Google-PLE-Agent-Harness.git
cd Google-PLE-Agent-Harness

# Copy the template to your home directory (OUTSIDE the repo) and lock down permissions
cp .env.example ~/ple-local.env
chmod 600 ~/ple-local.env
nano ~/ple-local.env
```

Fill in **at minimum**:
- `HF_TOKEN=<your-read-token>`
- `MODEL_PROXY_URL=http://localhost:4000` and `MODEL_PROXY_KEY=<random-key>` (if using Option A), **or** your Option B/C variables.
- *Important:* Never set `JUDGE_API_KEY` without `JUDGE_BASE_URL` — `eval/run.py` aborts immediately to avoid sending keys to the wrong host.

If using **Option A (Vertex AI proxy)**, start it in a separate `tmux` window first:

```bash
gcloud auth application-default login
export VERTEXAI_PROJECT="<your-gcp-project-id>"
export MODEL_PROXY_KEY="<same-random-key-as-in-~/ple-local.env>"
# After Step 5 clones ~/ple-official:
~/ple-official/kit/model_proxy/start.sh
```

---

## 5. Run the Safe Read-Only Preflight Check

This verifies OS, CPU, RAM, free disk, Docker daemon, `uv`, `harbor`, repo integrity, LF endings, and external `~/ple-local.env` (**without** printing secret values or starting downloads):

```bash
bash scripts/run_official_eval.sh ~/ple-local.env --preflight-only
```

Wait until you see **`Preflight verdict: READY (0 fail, ...)`** before continuing.

---

## 6. Run a Small Smoke Test First (Recommended)

Before running all 29 tasks, test **1–2 fast non-MCP tasks** inside `tmux` to confirm Docker, Hugging Face download, model proxy, and judge grading all work end to end:

```bash
tmux new -s ple-eval
cd ~/Google-PLE-Agent-Harness
bash scripts/run_official_eval.sh ~/ple-local.env --tasks data-center-site-model
```

Detach anytime with `Ctrl-b` then `d`; reattach with `tmux attach -t ple-eval`.

---

## 7. Run the Full 29-Task Official Dev Evaluation

Once the smoke test passes cleanly:

```bash
cd ~/Google-PLE-Agent-Harness
bash scripts/run_official_eval.sh ~/ple-local.env
```

The turnkey script automatically:
1. Runs the read-only preflight check.
2. Clones and pins `google-research/ple` at exact SHA `40357c967e22240509792623c54ffd4a61e044d3`.
3. Verifies `harbor==0.20.0` with `websockets`.
4. Runs `uv run python -m kit validate` and `uv run python -m kit check --cancel-test`.
5. Executes all 29 public dev tasks with `uv run python eval/run.py` and exports `artifacts/` + `artifacts/manifest.json`.
6. Validates the exported folder with `uv run python -m kit artifacts`.

Monitor live progress in another terminal:

```bash
tail -f ~/ple-official/runs/*/attempt1/harbor.log
```

---

## 8. Recovering Partial Runs & Judge Failures

- **Judge error only (do not re-run harness):**
  ```bash
  cd ~/ple-official
  uv run python eval/run.py --regrade runs/<run-dir> --env-file ~/ple-local.env
  ```
- **Re-export artifacts from a finished/interrupted run directory:**
  ```bash
  cd ~/ple-official
  uv run python -m kit artifacts ~/Google-PLE-Agent-Harness --from runs/<run-dir>
  ```
- **Offline verification of committed `artifacts/`:**
  ```bash
  cd ~/ple-official
  uv run python eval/run.py --artifacts ~/Google-PLE-Agent-Harness --env-file ~/ple-local.env
  ```

---

## 9. Commit, Confirm `ready to submit`, Push & Update Kaggle Writeup

1. **Commit harness and `artifacts/` together** (so `manifest.json`'s `harness.tree` digest matches the submitted commit):
   ```bash
   cd ~/Google-PLE-Agent-Harness
   git add -A
   git status          # Double-check NO *.env or secret files are staged!
   git commit -m "feat: add official 29-task dev artifacts"
   ```
2. **Confirm `kit check` reports `ready to submit`:**
   ```bash
   cd ~/ple-official
   uv run python -m kit check ~/Google-PLE-Agent-Harness --env-file ~/ple-local.env
   ```
3. **Push to GitHub and record the exact 40-char SHA:**
   ```bash
   cd ~/Google-PLE-Agent-Harness
   git push origin main
   git rev-parse HEAD
   ```
4. **Update your submitted Kaggle Writeup** (`https://www.kaggle.com/competitions/physical-engineerings-last-exam/writeups/new-writeup-1797871176371`, editable until **Jan 6, 2027 at 4:59 AM GMT+5**):
   - Replace the `NOT RUN` status with the real `eval/run.py` 29-task scores (and document the dev/judge model used).
   - Regenerate Figures 2–3 if adding measured points (`python3 scripts/generate_figures.py`).
   - Update the 40-char commit SHA to the new `git rev-parse HEAD`.

---

## 10. Common Troubleshooting

| Symptom | Cause / Fix |
|---|---|
| `core.symlinks=false` error | Cloned on Windows `/mnt/c`. Re-clone directly inside Linux `~`. |
| `HF_TOKEN` 401/403 | Accept terms on the dataset page first and verify it is a **Read** token. |
| Docker bridge unreachable from judge container | Local proxy must bind to `0.0.0.0` (not `127.0.0.1`). `kit/model_proxy/start.sh` does this by default. |
| Out of disk during MCP world builds | 12 MCP world images take ~17 GB each. Use `docker system prune` carefully between unrelated builds or attach a larger SSD. |
| `manifest.json` digest mismatch | You edited harness files after running `eval/run.py`. Re-run affected tasks or avoid editing code after export. |
| `gemini-helium` pricing question | Default submission uses `google-cloud/gemini-4-hydrogen`; confirm Helium's fixed competition rate on the pinned Kaggle *Model Pricing Clarification* thread before switching. |
