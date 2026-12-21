# Project Status — Praxis-PLE Agent Harness

Last updated: **2026-12-21**  
Competition deadline: **January 5, 2027 (11:59 PM UTC)**

## Completed Work
- **Official Competition Verification:** Inspected Kaggle `Overview`, `Rules`, `Code`, `Writeups`, and `Discussion` tabs and pinned official pricing/model announcements.
- **Official Research Repo:** Downloaded and analyzed `google-research/ple` at `D:\Kaggle-Competitions\official-ple-repo\ple-main\` (`README.md`, `docs/*.md`, `kit/spec.py`, `kit/models.py`, `eval/dev_set.yaml`, `sample_submissions/`).
- **Project Structure:** Created complete standalone repo at `D:\Kaggle-Competitions\Google-PLE-Agent-Harness\` with exact Apache-2.0 `LICENSE` and verbatim official `taskbridge.py`.
- **Configuration & Models:** Added `submission.yaml` (default: `google-cloud/gemini-4-hydrogen`), `.env.example`, `pytest.ini`, `.gitattributes` (enforcing LF endings), `.gitignore`, and 5 drop-in `configs/*.yaml` profiles (`gemini-4-hydrogen`, `gemini-4-argon`, `claude-opus-5-5`, `glm-5.2`, `gpt-oss-120b`).
- **Core Agent Harness:**
  - `serve.py` — Official WebSocket serve protocol v1 entrypoint.
  - `src/models/registry.py` — All 11 Google-sponsored models, verified fixed Pareto pricing, `gemini-3.1-pro-preview` >200K tier handling.
  - `src/models/client.py` — Streaming SSE client with retries, Gemini/Claude/GPT-6 quirk guards, explicit Claude `cache_control` breakpoints, Responses API fallback, and live USD cost tracking.
  - `src/tools/container_tools.py` & `src/tools/mcp_registry.py` — Container tools + direct/ranked `mcp_find`/`mcp_call` MCP discovery.
  - `src/tools/ledger.py` — Persistent in-memory Engineering State Ledger surviving compaction.
  - `src/tools/domains/{structural,civil,electrical,mechanical}.py` — Generic engineering checklists & verified textbook calculators (100% Fair-Play compliant: zero task-ID branching).
  - `src/verification/{artifact_validator,calculation_checker,gate_evaluator}.py` — Format validation (`.py`, `.zip`, `.xlsx`, `.docx`, `.pdf`, `.ifc`, `.json`), unit conversion safety, and `G=1` hard-gate auditing.
  - `src/agent/{orchestrator,prompts,compaction}.py` — Adaptive `Planner → Worker → Independent PE Verifier → Fix` loop + fast mode (`< 600s`) + two-stage compaction preserving Claude thinking signatures and ledger state.
  - `src/evaluation/{metrics,experiments}.py` — Exact `s = 0.4p + 0.6·G·O'` formula, `0.138` Pareto gate, and JSONL experiment logger.
- **Visuals & Documentation:**
  - Generated and visually inspected 4 publication-grade PNG figures in `reports/figures/`: `cover_banner.png`, `fig1_architecture.png` (polished zero-overlap layout), `fig2_model_pricing_pareto_space.png`, `fig3_dev_set_domain_breakdown.png`.
  - Built and headless-executed `notebooks/ple_agent_harness_kaggle.ipynb` (`nbformat 4.5`, 14 cells) — updated `prompt_context_tokens=100_000` so illustrative cumulative 2M-token costs match Figure 2 exactly.
  - Wrote `README.md`, `docs/ARCHITECTURE.md`, and Stage-1 draft `reports/kaggle_writeup.md` (1,605 words, under 2,000-word limit).
- **Local QA & Testing:**
  - `pytest -v`: **27/27 passed** (unit, official `kit.spec` schema checks, secret scan, compaction/MCP, single-role protocol v1 E2E, and multi-role `Plan → Work → Verify → Fix` Claude cache-control E2E).
  - `scripts/check_submission.py`: Local checks passed; exact `google-research/ple` `kit.spec` validation passed.
  - Portable MinGit (`git version 2.56.1.windows.2`) installed at `D:\Kaggle-Competitions\tools\mingit\`; repository initialized on branch `main` with `core.autocrlf=input` / `core.eol=lf` and clean initial commit created locally (NOT pushed publicly).

## Remaining Blockers / Honest Disclosure (Require User / External Host)
1. **Live 29-Task Dev Run & Official `artifacts/`:** Requires a Linux/WSL2 host with **Docker Desktop**, **Harbor 0.20.0**, a gated **Hugging Face read token** (`google/physical-engineerings-last-exam`), and model proxy credentials (`MODEL_PROXY_URL` / `MODEL_PROXY_KEY`). This Windows machine has no Docker/WSL distro and very low `C:\` free space (~327 MB). **Zero benchmark scores or `artifacts/` have been fabricated.**
2. **Kaggle Account Notebook & Writeup Submission:** Browser is not logged into Kaggle; creating a hosted Kaggle notebook, pushing the repo to GitHub, pasting the 40-char commit SHA, confirming eligibility, and submitting the final Writeup require user login and explicit approval.
3. **Final Pre-Submission Updates (before January 5, 2027, 11:59 PM UTC):** After running `uv run python eval/run.py` on >= 2 models, replace `*Pending*` cells in `reports/kaggle_writeup.md`, overlay real dev scores & failure counts on Figures 2–3, run `uv run python -m kit check`, commit harness + `artifacts/` together in a single commit, push to GitHub, and submit on Kaggle Writeups.
