# Project Status — Praxis-PLE Agent Harness

Last updated: **2026-12-22**  
Competition deadline: **January 5, 2027 (11:59 PM UTC)** / **Jan 6, 2027 at 4:59 AM GMT+5**  
Upstream reference synced: **`google-research/ple` commit `40357c967e` (2026-12-22T07:24:03Z)**

## Completed & Verified Work
- **Checkpoint Recovery Confirmed:** All previous commits (`f404035`, `84980c5`, `9c7d3a1`) intact; zero corruption, zero symlinks, zero CRLF files across the entire repo (`CRLF files found: 0`).
- **12-Model Consistency Audit:** Fixed the last two stale `"11 Google-sponsored models"` docstrings in `src/agent/orchestrator.py` and `src/models/client.py`, plus updated `docs/ARCHITECTURE.md` and `reports/kaggle_writeup.md`.
- **Official Upstream Verification (`40357c967e`):**
  - **12/12 exact parity** with `kit.models.GOOGLE_CLOUD` (includes `google-cloud/gemini-helium`).
  - **`xhigh` reasoning effort** enabled on `submission.yaml` (`gemini-4-hydrogen`), `configs/gemini-4-hydrogen.yaml`, and `configs/gemini-helium.yaml`; `gemini-4-argon` and `gemini-4-carbon` remain capped at `high`.
  - **Helium pricing transparency:** `$1.50 / $7.50 / $0.075` (implicit cache) reflects published Google API pricing; confirm whether the pinned Kaggle *Model Pricing Clarification* thread adds an official override once updated.
  - **Host `artifacts/` clarification incorporated:** Per Kaggle Staff discussion, dev `artifacts/` may be generated using a local open-weight or alternative API model (documented in the Writeup), while setting `model_api` in `submission.yaml` to a `google-cloud/<id>` model for Stage 2.
- **Standalone Kaggle Notebook Upgrade:** Rebuilt `notebooks/ple_agent_harness_kaggle.ipynb` (`14 cells`, `19,837 bytes`, LF line endings) so it executes cleanly with **zero errors** both inside the live repository **and** standalone on Kaggle (synchronized snapshot fallback, zero fabricated scores). Verified in both modes!
- **Automated Tests & Non-Docker `kit/check.py` Parity:**
  - `pytest -v`: **30/30 passed** in `25.79s` (0 warnings) — includes **4 live WebSocket Protocol v1 E2E tests**: single-worker flow, multi-role `Plan → Work → Verify → Fix` (Claude `cache_control`), official `kit/check.py`-mirrored Streamable-HTTP SSE MCP roundtrip (`apps__secret_word`), and graceful `cancel` → `done`.
  - **Linux CI Workflow Added:** `.github/workflows/ci.yml` runs `pytest`, official `google-research/ple` (`40357c967e`) Linux `kit validate` + `kit models`, notebook execution, and LF check on every push to `main`.
  - **Turnkey Official Eval Script Added:** `scripts/run_official_eval.sh` (LF endings) automates `kit validate`, `kit check --cancel-test`, `eval/run.py`, and `kit artifacts` on any Docker/Linux host.
  - `scripts/check_submission.py` (`kit.spec`): **Passed** (`name=praxis-ple-harness`, `model_api=google-cloud/gemini-4-hydrogen`, `local_only=False`).
  - Line endings: **0 CRLF files**.
  - Symlinks: **0**.
  - `submission.yaml` size: **556 / 16,384 bytes**.
  - Secret / credential / email / password scan: **0 hits**.
- **Writeup:** `reports/kaggle_writeup.md` synced to **30/30 tests & 4 E2E tests** (**1,780 / 2,000 words**).

## Live Kaggle Progress Captured (Verified from Browser Session)
- **Kaggle Account:** Signed in as `Shahzaib` (`mshahzaibali`); competition already joined; deadline **Jan 6, 2027 at 4:59 AM GMT+5**.
- **Saved Kaggle Writeup Draft (`4/6 Complete`, NOT submitted):**
  - URL: `https://www.kaggle.com/competitions/physical-engineerings-last-exam/writeups/new-writeup-1797871176371`
  - Completed fields: **Title** (`80`-char limit clipped final `s` of `Harness` — shorten cleanly on next pass, e.g., `Praxis-PLE: Hard-Gate-Verified Engineering Agent Harness`), **Subtitle**, **Card & Thumbnail Image** (`cover_banner.png`), **Submission Track** (`Main Track`).
  - Remaining **2/6** checklist items: **Project Description** (body + Figures 1–3) and **Project Links** (GitHub URL + 40-char commit SHA).
- **Kaggle Notebooks Observed:**
  - Existing **Private** Competition Notebook (saved, `Version 1 of 1`, `8.7s run - successful`): `https://www.kaggle.com/code/mshahzaibali/praxis-ple-autonomous-agent-harness-for-physical`
  - Old draft `notebook15ff94d72b` returned `404 Not found`.
  - Empty drafts observed: `notebook7f9e805a5f` and `notebook952f14e7e9` (avoid creating duplicates; update `praxis-ple-autonomous-agent-harness-for-physical` instead).

## Remaining Blockers (Honest Disclosure)
1. **Browser Subagent Quota (`429 RESOURCE_EXHAUSTED`):**
   - The `browser` subagent running on `Model: "flash"` hit `Individual quota reached. Resets in 166h57m57s` while finishing the Kaggle notebook import. Per policy, model switching requires explicit user confirmation (or wait for reset).
2. **Critically Low `C:` Free Space:**
   - Free space checked at **`0.07 GB` on `C:\`** (`7.57 GB` on `D:\`, `10.87 GB` on `E:\`). Free space on `C:\` before further uploads or Windows operations.
3. **GitHub Repository Publication:**
   - Local `main` branch is clean and ready (`remote -v` empty); `gh` CLI is not installed and no GitHub plugin account is connected.
4. **Full Official `uv run python -m kit check` & 29-Task `eval/run.py`:**
   - Local Windows 10 Pro host (Dell Latitude E7470, i5-6300U **2C/4T**, **7.89 GB RAM**) lacks Docker/WSL2/`uv`/Harbor `0.20.0`, `HF_TOKEN`, and model proxy credentials, and is below the official `eval/README.md` minimum (**6+ CPUs, 16.25 GB Docker VM RAM, ~10 GB base + ~17 GB per MCP world image**, Linux `fcntl`). Use `scripts/run_official_eval.sh` on a Linux/Docker VM.
   - **Zero benchmark scores or `artifacts/` have been fabricated.**
5. **Final Submission & Eligibility Approval:**
   - Final Kaggle Writeup submission, repository push, age/eligibility declarations, and attaching the final 40-char commit SHA (with official `artifacts/`) require human review and explicit approval before **January 5, 2027 (11:59 PM UTC)**.
