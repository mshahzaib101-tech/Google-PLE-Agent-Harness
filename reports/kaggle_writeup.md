# Praxis-PLE: Domain-Aware, Hard-Gate-Verified Autonomous Engineering Agent Harness

> **GitHub Repository:** https://github.com/mshahzaib101-tech/Google-PLE-Agent-Harness  
> **Code-Pinned Commit SHA (40-char):** `bf328618a4ea4e0058c44989dc4a0b97b6cb43ed`  
> **Kaggle Notebook (Private, Version 2 of 2, Successful in 19.5s):** https://www.kaggle.com/code/mshahzaibali/praxis-ple-autonomous-agent-harness-for-physical  
> **Target Stage-2 Model:** `google-cloud/gemini-4-hydrogen` (`REASONING_EFFORT: "xhigh"`)  
> **Local Verification:** `30/30` automated `pytest` tests passed locally (Python 3.13.5, `25.92s`) and `scripts/check_submission.py` passed (`kit.spec`, `local_only=False`, 12/12 model parity vs `google-research/ple@40357c967e22240509792623c54ffd4a61e044d3`, 0 secret-scan hits).  
> **GitHub Actions Linux CI:** Run `53122998068` **PASSED** on both Python 3.12 and Python 3.13 (https://github.com/mshahzaib101-tech/Google-PLE-Agent-Harness/actions/runs/53122998068) — passed `pytest -v` (`30/30`), official Linux `python -m kit models` and `python -m kit validate` (pinned to `google-research/ple@40357c967e22240509792623c54ffd4a61e044d3`), headless 14-cell notebook execution, and LF line-ending checks.  
> **Official 29-Task Evaluation Status:** **NOT RUN** — official `eval/run.py` and `artifacts/` remain pending due to local hardware/Docker/WSL2 resources, gated `HF_TOKEN`, and model proxy credentials. No official benchmark scores are claimed or fabricated.  
> **Kaggle Writeup Submission:** **`Submitted!`** at https://www.kaggle.com/competitions/physical-engineerings-last-exam/writeups/new-writeup-1797871176371 (editable until Jan 6, 2027 at 4:59 AM GMT+5).

---

## Headline Finding

Physical-Engineering's Last Exam (PLE) breaks standard single-loop coding agents for two structural reasons: **(1) asymmetric hard-constraint penalties** (`s = 0.4p + 0.6·G·O'`, where violating *one* safety or feasibility constraint sets `G = 0` and caps item score at `0.40`), and **(2) long-horizon context drift** across multi-file CAD/PDF/spreadsheet folders. **Praxis-PLE** addresses both directly through a **Planner → Compute-First Worker → Independent PE Verifier** loop anchored by an in-memory **Engineering State Ledger** that survives context compaction and enforces `G = 1` checks before completion, while routing by default to `google-cloud/gemini-4-hydrogen` (`$1.50/$7.50/$0.075` cached per 1M tokens) for strong performance-cost Pareto efficiency.

![Cover Banner](figures/cover_banner.png)

---

## 1. System Architecture & Design

![Figure 1: Praxis-PLE Architecture Diagram](figures/fig1_architecture.png)

Praxis-PLE implements the official `google-research/ple` WebSocket serve protocol v1 (`submission.yaml`, `serve.py`, `taskbridge.py`) with strictly modular Python components under `src/`:

- **Adaptive Multi-Role Orchestrator (`src/agent/orchestrator.py`):**
  - **Planner (8% time budget, read-only):** Audits the workspace, identifies every required deliverable path and format, extracts hard constraints, and logs them into the persistent ledger.
  - **Worker (compute-first):** Performs all calculations in Python (never mental math), checks units at every transfer, writes working drafts early (since container files are graded even on timeout), and tracks verified quantities.
  - **Independent PE Verifier (20% time budget, fresh context, read-only):** Re-opens deliverables on disk, validates file integrity (`.py`, `.zip`, `.xlsx`, `.docx`, `.pdf`, `.ifc`, `.json`), recomputes critical numbers, and audits hard constraints. Returns `PASS` or numbered file-specific gaps for up to 2 Worker fix rounds.
  - **Fast Mode:** Tasks shorter than 600s bypass plan/verify overhead so smoke, MCP, and cancel checks finish rapidly.
- **Engineering State Ledger (`src/tools/ledger.py`):** Virtual harness-local tools (`ledger_update`, `ledger_read`) store deliverables, hard/soft constraints, verified values with units, and assumptions in memory without polluting task deliverable directories.
- **Two-Stage Context Compaction (`src/agent/compaction.py`):** Stage 1 trims old already-read tool outputs (preserving the 12 most recent and any unread outputs); Stage 2 summarizes older turns while preserving Claude signed thinking blocks **and** re-injecting the live ledger verbatim.
- **Dynamic MCP Discovery (`src/tools/mcp_registry.py`):** Exposes small MCP catalogs directly (`<= 128` tools, `<= 40 KB` schema JSON); larger catalogs switch automatically to ranked `mcp_find` + `mcp_call` search tools to prevent prompt bloat.
- **Resilient 12-Model Client (`src/models/client.py`):** Synced with `google-research/ple` (`40357c967e`, 2026-12-22), including `gemini-helium`. Streams SSE responses with deadline-aware retries (`5s–120s`), preserves Gemini thought signatures and Claude ephemeral `cache_control` breakpoints, supports automatic Responses API fallback, and guards against provider HTTP 400 pitfalls (`xhigh` for Neon/Hydrogen/Helium, `high` cap for Argon/Carbon, never sending `thinkingBudget`, never sending `temperature`/`top_p` or forced tool choices to Claude Opus 5.5).

---

## 2. Engineering Reasoning Across Four Disciplines

PLE spans **85 expert-reviewed tasks**: **29 public dev** and **56 hidden test** (6 Structural, 9 Civil, 18 Electrical, 23 Mechanical). Praxis-PLE activates general textbook engineering checklists (`src/tools/domains/`) purely from generic prompt vocabulary—zero task-ID detection, zero hard-coded answers:

- **Structural:** Load-path equilibrium (`sum(V_applied) == sum(R_walls)`), diaphragm shear/chord checks, DCR `<= 1.0`, ASCE 7 / AISC / AISI edition checks, revision-cloud traceability.
- **Civil & Geotechnical:** Boring-log traceability, immediate vs consolidation settlement, hydrostatic/shoring stability, broad-crested weir hydraulics, Proctor compaction audits, estimate line-item reconciliation.
- **Electrical:** Exact AC voltage-drop (1Φ/3Φ with `R cosθ + X sinθ`), NEC ampacity derating, PV interconnection/backfeed/PTO blocker checklists, Division 26 spec cross-references.
- **Mechanical / MEP / Fire:** Clash-free IFC4 geometry verification, hydronic flow (`GPM = BTU/h / (500·ΔT)`), real vs nominal NPV/LCC discipline, flushing/passivation hold points, LES `D*/dx` mesh-resolution bands.

### Reference Workflow Walkthrough (Structural & MEP Archetypes)

A licensed engineer reviewing a lateral diaphragm or MEP routing package does **not** jump straight to drafting output files. First, they inventory every sheet, code edition, and datum offset; second, they set up parametric Python calculations with explicit units; third, they run independent equilibrium or clash checks before issuing deliverables. Praxis-PLE mirrors this exact sequence across its three isolated roles so the Worker's own confirmation bias cannot hide a missing sheet index, an unclosed STEP `END-ISO-10303-21;` footer, or a single failed hard constraint.

---

## 3. Efficiency, Scaling & Model Pricing Landscape

![Figure 2: Official Fixed-Rate Model Pricing Landscape](figures/fig2_model_pricing_pareto_space.png)

Stage 2 ranks finalists by **mean score across 3 independent runs × 56 hidden tasks (168 runs)** among systems lying on the **performance–cost Pareto frontier** above the `0.138` minimum qualification score.

For our default submission we selected **`google-cloud/gemini-4-hydrogen`**:

- **$1.50 / $7.50 / $0.075 cached per 1M tokens** (fixed competition Pareto pricing).
- **2.67× lower uncached cost** and **2.67× lower cached cost** than `gemini-4-argon`, `gemini-4-carbon`, and `claude-opus-5-5` (`$4.00/$20.00/$0.20`), enabling deeper verification iterations and fix rounds within the same dollar budget.
- Automatic prefix caching and a 1M-token context window (compaction threshold tuned to `180K` tokens).

> *Live Score-vs-Cost Curve & Scaling Analysis:* **[PENDING]** — Populate this plot with real `results.json` points from `eval/run.py` across compute budgets (e.g., `MAX_FIX_ROUNDS = 0, 1, 2` and `ENABLE_PLAN_VERIFY = 0 vs 1`).

---

## 4. Benchmark Composition & Failure Analysis

![Figure 3: Official PLE Benchmark Composition](figures/fig3_dev_set_domain_breakdown.png)

Across the 29 public dev tasks (`eval/dev_set.yaml`), grading splits across deterministic `checks`, hybrid `checks-judge`, and LLM `rubric` evaluations:

| Discipline | Public Dev | Hidden Test | Key Failure Risks Targeted by Praxis-PLE |
|---|---:|---:|---|
| Structural | 4 | 6 | Unit conversion drift (`psf`→`plf`→`kips`), broken equilibrium, incomplete EOR dispositions |
| Civil | 9 | 9 | Uncited soil parameters, wrong datum, compaction/estimate arithmetic errors |
| Electrical | 9 | 18 | Missing NEC derating, `√3` vs `2` voltage-drop errors, missing PTO blockers |
| Mechanical | 7 | 23 | 3D IFC clashes, mixed real/nominal LCC rates, non-converging simulation disposition |
| **Total** | **29** | **56** | **Hard-constraint violation (`G=0`) caps score at `0.40`** |

### Ablation Plan & Measured Status

| Experiment | Configuration | Model | Dev Mean (29) | Avg Cost ($) | Status |
|---|---|---|---:|---:|---|
| Baseline | `ENABLE_PLAN_VERIFY=0`, `ENABLE_DOMAIN_GUIDANCE=0` | `gemini-4-hydrogen` | *Pending* | *Pending* | Requires Docker/HF |
| + Plan-Verify | `ENABLE_PLAN_VERIFY=1`, `MAX_FIX_ROUNDS=2` | `gemini-4-hydrogen` | *Pending* | *Pending* | Requires Docker/HF |
| + Domain + Ledger | Full Praxis-PLE | `gemini-4-hydrogen` | *Pending* | *Pending* | Requires Docker/HF |
| Cross-Model 2 | Full Praxis-PLE | `gpt-oss-120b` | *Pending* | *Pending* | Requires Docker/HF |
| Cross-Model 3 | Full Praxis-PLE | `glm-5.2` / `claude-opus-5-5` | *Pending* | *Pending* | Requires Docker/HF |

*Real dev-set failure modes (specific drawing misreads, code clause errors, unit slips) will be inserted verbatim from `runs/*/attempt1/jobs/` after executing `eval/run.py`.*

---

## 5. Cross-Model Generalizability

Praxis-PLE separates provider-specific wire quirks (`src/models/registry.py` and `src/models/client.py`) from the core engineering orchestrator, with drop-in `configs/*.yaml` profiles for switching across **Gemini 4 Hydrogen/Argon**, **Claude Opus 5.5**, **GLM 5.2**, and **gpt-oss 120B** without changing source code.

| Model (`google-cloud/<id>`) | Input / Output / Cached ($/1M) | Context Window | Key Harness Adaptation | Measured 29-Dev Score |
|---|---|---|---|---|
| `gemini-4-hydrogen` *(target)* | $1.50 / $7.50 / $0.075 | 1,048,576 | `xhigh` effort (no `thinkingBudget`), sig preservation | *Pending `eval/run.py`* |
| `gemini-helium` *(added Dec 22)* | $1.50 / $7.50 / $0.075* | 1,048,576 | `xhigh` effort (no `thinkingBudget`), implicit cache | *Pending `eval/run.py`* |
| `gemini-4-argon` | $4.00 / $20.00 / $0.20 | 1,048,576 | `high` effort (no `max`/`thinkingBudget`), sig preservation | *Pending `eval/run.py`* |
| `claude-opus-5-5` | $4.00 / $20.00 / $0.20 | 200,000 | Explicit `cache_control`, signed thinking kept, no `temperature` | *Pending `eval/run.py`* |
| `glm-5.2` | $1.40 / $4.40 / $0.14 | 200,000 | `max` effort, compact at 140K | *Pending `eval/run.py`* |
| `gpt-oss-120b` | $0.09 / $0.36 / N/A | 131,072 | Compact at 90K, max output 16K | *Pending `eval/run.py`* |

---

## 6. Verification, Limitations, Future Work & Conclusion

### Verified Locally (Zero Fabricated Scores)
- **Official Schema & Model Parity:** `submission.yaml` and all 6 `configs/*.yaml` profiles passed `google-research/ple/kit/spec.py` (`local_only=False`), with 12/12 parity against `kit.models.GOOGLE_CLOUD` (`40357c967e`) and **0 secret-scan hits**.
- **Automated Test Suite (`pytest -v`):** **30/30 passed** (0 warnings) covering fixed pricing (including `gemini-3.1-pro-preview`'s `>200K` tier), Gemini `xhigh`/`high` quirk guards, 4 engineering domain toolkits, format validators (`.py`, `.ifc`, `.pdf`, `.zip`, `.json`), two-stage compaction with ledger preservation, MCP discovery, exact PLE scoring (`0.4p + 0.6·G·O'`), and Pareto frontier filtering.
- **Four Live WebSocket Protocol v1 E2E Tests:** Spawned real `serve.py` against mock OpenAI SSE servers confirming: (a) fast single-worker flow (`task → ledger_update → write_file → read_file → usage → done`), (b) full multi-role `Plan → Work → Independent Verify → Fix` flow with verified Claude ephemeral `cache_control` breakpoints, (c) Streamable-HTTP SSE MCP roundtrip mirroring official `kit/check.py` (`apps__secret_word`), and (d) graceful `cancel` timeout emitting `done`.
- **CI & Turnkey Eval Automation:** GitHub Actions run `53122998068` **PASSED** on both Python 3.12 and Python 3.13 (`pytest -v`, official Linux `python -m kit models` & `python -m kit validate` pinned to `40357c967e22240509792623c54ffd4a61e044d3`, headless 14-cell notebook check, and LF endings). Includes `scripts/run_official_eval.sh` for one-command Docker/Harbor execution.

### Hardware & Evaluation Environment Blocker
The local Windows 10 Pro host (Build 19045, Dell Latitude E7470, Intel i5-6300U **2 cores / 4 threads**, **7.89 GB RAM**, **`0.35 GB` free on `C:\`**, **`7.56 GB` free on `D:\`**, **`13.12 GB` free on `E:\`**) has virtualization enabled in firmware but lacks Docker, a WSL2 Linux distro, `uv`, Harbor `0.20.0`, `HF_TOKEN`, and model proxy credentials, and falls below the official `eval/README.md` minimum (**6+ CPUs, 16.25 GB Docker VM RAM, 10 GB base images + ~17 GB per MCP world image**). Official `python -m kit` CLI also requires Linux (`fcntl`).

### Future Improvements & Conclusion
Before the **January 5, 2027** deadline, executing `uv run python -m kit check` and `uv run python eval/run.py` on a Linux/Docker VM (with gated `HF_TOKEN` and model proxy credentials — or a local open-weight model documented here per host guidance) will produce official `artifacts/` and measured scores across ≥ 2 models to populate the *Pending* cells and Figures 2–3 overlays. Key post-evaluation engineering targets include PDF blueprint/table extraction helpers, adaptive verification-round routing by task complexity, and prompt-caching cost ablations.

**Praxis-PLE** delivers a clean, Apache-2.0, Fair-Play-compliant agent harness engineered directly around PLE's hard-constraint scoring and long-horizon context realities, ready for immediate Docker/WSL2 benchmarking once an evaluation host and authorized credentials are provided.

*\*`gemini-helium` rate reflects published Google API pricing ($1.50/$7.50/$0.075 implicit cache); confirm fixed competition rate on the pinned Kaggle Discussion thread.*

---

## 7. Engineering Safety Disclaimer & References

AI-generated engineering deliverables are **not certified** and must be independently checked and stamped by a licensed Professional Engineer before real-world construction or operation.

1. Han, R. et al. (2026). *PLE: Physical-Engineering's Last Exam.* [arXiv:2610.30537](https://arxiv.org/abs/2610.30537).
2. Google Research. *PLE Competition Kit.* [github.com/google-research/ple](https://github.com/google-research/ple).
3. Kaggle. *Google – Agent Harness on Physical-Engineering's Last Exam.* [Competition Page](https://www.kaggle.com/competitions/physical-engineerings-last-exam).
