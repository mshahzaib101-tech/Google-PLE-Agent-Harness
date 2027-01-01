# Praxis-PLE: Hard-Gate-Verified Engineering Agent Harness

> **Google – Agent Harness on Physical-Engineering's Last Exam (PLE)**  
> An original, domain-aware, hard-gate-verified autonomous engineering agent harness implementing the official `google-research/ple` WebSocket serve protocol v1.

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-2EA44F.svg)](LICENSE)
[![Protocol: PLE v1](https://img.shields.io/badge/Protocol-PLE_Serve_v1-009FDB.svg)](https://github.com/google-research/ple)
[![Default Model](https://img.shields.io/badge/Default_Model-gemini--4--hydrogen_(xhigh)-FBBF24.svg)](submission.yaml)
[![Tests: 30 Passed](https://img.shields.io/badge/Local_Tests-30%2F30_Passed-4ADE80.svg)](tests/)
[![Praxis-PLE CI](https://github.com/mshahzaib101-tech/Google-PLE-Agent-Harness/actions/workflows/ci.yml/badge.svg)](https://github.com/mshahzaib101-tech/Google-PLE-Agent-Harness/actions/runs/53122998068)

> **Engineering Safety Notice:** AI-generated engineering calculations, drawings, memos, and CAD/IFC outputs are **not certified** for real-world construction, permitting, or operation without review and stamping by a licensed Professional Engineer (PE/SE).

---

## 1. Project Overview & Competition Details
- **Competition:** [Google – Agent Harness on Physical-Engineering's Last Exam](https://www.kaggle.com/competitions/physical-engineerings-last-exam) (Kaggle Featured Hackathon, **$400,000** prize pool, final deadline **January 5, 2027, 11:59 PM UTC**).
- **Upstream Benchmark Repo:** [`google-research/ple`](https://github.com/google-research/ple) (pinned to full SHA **`40357c967e22240509792623c54ffd4a61e044d3`**, 2026-12-22 — **12 Google-sponsored models**).
- **Kaggle Companion Notebook:** [`praxis-ple-autonomous-agent-harness-for-physical`](https://www.kaggle.com/code/mshahzaibali/praxis-ple-autonomous-agent-harness-for-physical) *(Private, Version 2 of 2 Successful — 14 cells, 19.5s CPU)*.
- **Kaggle Writeup Submission:** [`Praxis-PLE: Hard-Gate-Verified Engineering Agent Harness`](https://www.kaggle.com/competitions/physical-engineerings-last-exam/writeups/new-writeup-1797871176371) *(Status: **`Submitted!`** — 6/6 checklist, 1,003/2,000 words, referencing code-pinned commit `bf328618a4ea4e0058c44989dc4a0b97b6cb43ed`)*.

## 2. Problem Statement & Objectives
PLE evaluates autonomous agents on **85 long-horizon, real-world engineering tasks** (**29 public dev** + **56 hidden test**: 6 Structural, 9 Civil, 18 Electrical, 23 Mechanical). Tasks run up to 6 hours inside isolated, network-disabled containers containing drawings, soil borings, spreadsheets, specs, and local MCP app servers.

Standard single-loop coding agents fail for two reasons:
1. **Asymmetric hard-constraint penalties:** Constrained items score `s = 0.4·p + 0.6·G·O'`, where failing *even one* safety or feasibility constraint sets `G = 0` and caps item score at **`0.40`**.
2. **Long-horizon context drift:** Multi-file investigations rapidly exhaust context windows, causing agents to lose units, deliverables, or code clauses during compaction.

**Objective:** Build a modular, Fair-Play-compliant, multi-model agent harness that maximizes hard-gate reliability (`G = 1`) and performance–cost Pareto efficiency.

## 3. Key Contributions
1. **Multi-Role Hard-Gate Workflow (`src/agent/orchestrator.py`):** Isolates **Planner** (read-only), **Compute-First Worker**, and **Independent PE Verifier** (fresh context, read-only) with up to 2 fix rounds, plus adaptive fast mode for short `< 600s` checks.
2. **Persistent Engineering State Ledger (`src/tools/ledger.py`):** Tracks deliverables, hard/soft constraints, verified calculations (with units), and assumptions in memory across context compaction without polluting deliverable folders.
3. **Four Generic Engineering Domain Toolkits (`src/tools/domains/`):** Prompt-vocabulary-based checklists and textbook Python verifiers across Structural, Civil, Electrical, and Mechanical disciplines — **zero task-ID branching**.
4. **12-Model Resilient Streaming Client (`src/models/`):** Fixed competition Pareto pricing tracker, provider-quirk guards (`xhigh` for Neon/Hydrogen/Helium, `high` cap for Argon/Carbon, Claude ephemeral `cache_control`, signed thinking preservation, Responses API fallback).
5. **Dynamic MCP Discovery (`src/tools/mcp_registry.py`):** Direct tool registration (`<= 128` tools, `<= 40 KB` JSON) with automatic ranked `mcp_find`/`mcp_call` proxy fallback.

## 4. Architecture & Workflow
![Praxis-PLE Architecture](reports/figures/fig1_architecture.png)

1. **Recon & Plan (8% time, read-only):** Inventories workspace files/MCP tools, records deliverable paths/formats and `HARD` constraints in `EngineeringLedger`.
2. **Compute-First Work:** Runs all calculations in Python, writes working drafts early (files survive timeout), validates formats and units, updates ledger.
3. **Independent PE Verify (20% time, fresh context, read-only):** Re-opens deliverables on disk, runs automated gate evaluation, checks integrity/calculations, and emits `PASS` or numbered file-specific gaps for up to `MAX_FIX_ROUNDS = 2`.
4. **Two-Stage Compaction (`src/agent/compaction.py`):** Trims old read tool outputs first, then summarizes older turns while preserving Claude thinking signatures and re-injecting the live ledger.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for container limits and protocol details.

## 5. Four Engineering Domains
| Discipline | Public Dev | Hidden Test | Key Verification Helpers (`src/tools/domains/`) |
|---|---:|---:|---|
| **Structural** | 4 | 6 | Load equilibrium, diaphragm unit shear & chord force, DCR `<= 1.0`, ASCE 7 / AISC / AISI checks |
| **Civil & Geotech** | 9 | 9 | Broad-crested weir flow, FoS, Proctor compaction acceptance, estimate row reconciliation |
| **Electrical** | 9 | 18 | AC voltage-drop (1Φ/3Φ w/ reactance & PF), NEC ampacity derating, PV/PTO blocker checklist |
| **Mechanical / MEP / Fire** | 7 | 23 | Hydronic GPM & pipe velocity, NPV/LCC cash flows, LES `D*/dx` mesh ratio, IFC4 checks |

## 6. Technology Stack
- **Runtime:** Python 3.12+ (container) / 3.13 (local QA), `openai==3.26.1`, `websockets==15.0.1`
- **Protocol:** Official `google-research/ple` WebSocket serve protocol v1 (`taskbridge.py`, Apache-2.0)
- **Dev & QA:** `pytest`, `pytest-asyncio`, `pyyaml`, `numpy`, `matplotlib`, GitHub Actions Linux CI

## 7. Twelve Google-Sponsored Model Configurations
Synced against `google-research/ple` commit `40357c967e` (2026-12-22):

| `model_api` (`google-cloud/<id>`) | Input / Output / Cached ($/1M) | Default Effort | Context Window | Config Profile |
|---|---|---|---:|---|
| `gemini-4-hydrogen` *(default target)* | $1.50 / $7.50 / $0.075 | `xhigh` | 1,048,576 | `submission.yaml`, `configs/gemini-4-hydrogen.yaml` |
| `gemini-helium` *(added 2026-12-22)* | $1.50 / $7.50 / $0.075* | `xhigh` | 1,048,576 | `configs/gemini-helium.yaml` |
| `gemini-4-neon` | $3.00 / $15.00 / $0.15 | `xhigh` | 1,048,576 | Registry ready |
| `gemini-4-carbon` | $4.00 / $20.00 / $0.20 | `high` | 1,048,576 | Registry ready |
| `gemini-4-argon` | $4.00 / $20.00 / $0.20 | `high` | 1,048,576 | `configs/gemini-4-argon.yaml` |
| `gemini-3.8-flash` | $1.50 / $7.50 / $0.15 | `high` | 1,048,576 | Registry ready |
| `gemini-3.1-pro-preview` | $2.00 / $12.00 / $0.20† | `high` | 1,048,576 | Registry ready |
| `claude-opus-5-5` | $4.00 / $20.00 / $0.20 | `max` | 200,000 | `configs/claude-opus-5-5.yaml` |
| `glm-5.2` | $1.40 / $4.40 / $0.14 | `max` | 200,000 | `configs/glm-5.2.yaml` |
| `llama-4-maverick` | $0.35 / $1.15 / N/A | none | 256,000 | Registry ready |
| `gemma-4-26b` | $0.15 / $0.60 / $0.015 | `high` | 131,072 | Registry ready |
| `gpt-oss-120b` | $0.09 / $0.36 / N/A | `high` | 131,072 | `configs/gpt-oss-120b.yaml` |

*\*Helium rate reflects published Google API pricing (implicit cache); confirm fixed competition rate on the pinned Kaggle thread. †Above 200K context: `$4.00 / $18.00 / $0.40`.*

## 8. Repository Structure
```text
Google-PLE-Agent-Harness/
├── submission.yaml                # Official PLE spec (default: google-cloud/gemini-4-hydrogen)
├── serve.py                       # WebSocket protocol v1 entrypoint
├── taskbridge.py                  # Official Apache-2.0 protocol bridge
├── pyproject.toml                 # Package & pytest metadata
├── requirements.txt               # Minimal pinned container deps (openai, websockets)
├── requirements-dev.txt           # Local testing & figure deps
├── .env.example                   # Safe placeholder env template (never commit secrets)
├── .github/workflows/ci.yml       # Ubuntu Linux pytest + official kit validate CI
├── LICENSE                        # Apache-2.0 (code); writeup/docs CC BY 4.0
├── PROJECT_STATUS.md              # Verified checkpoint & blocker tracker
├── configs/                       # 6 drop-in Google-sponsored model profiles
├── src/
│   ├── agent/                     # Orchestrator, prompts, two-stage compaction
│   ├── models/                    # 12-model registry & resilient SSE client
│   ├── tools/                     # Container tools, MCP registry, ledger, 4 domain toolkits
│   ├── verification/              # Artifact format validator, unit checker, G-gate evaluator
│   └── evaluation/                # Exact PLE scoring formula, Pareto frontier, JSONL logger
├── tests/                         # 30 unit, kit.spec, secret & live WS/MCP/cancel E2E tests
├── notebooks/                     # Standalone-safe 14-cell Kaggle companion notebook
├── scripts/                       # Figure generator, notebook builder, portable validator, eval runner
├── docs/ARCHITECTURE.md           # Technical architecture & Fair-Play guarantees
├── reports/                       # Stage-1 writeup draft & 4 PNG figures
└── artifacts/                     # Reserved for official `eval/run.py` outputs (not fabricated)
```

## 9. Installation, Configuration & Execution
```bash
# Local development & QA
python -m pip install -r requirements-dev.txt

# Optional: point to your google-research/ple checkout for official kit.spec checks
export PLE_REPO_PATH=/path/to/ple

# Run tests, portable pre-submission validator, and regenerate figures/notebook
python -m pytest -v
python scripts/check_submission.py
python scripts/generate_figures.py
python scripts/build_notebook.py
```

To switch target foundation models, copy any profile from `configs/` over `submission.yaml` (e.g., `cp configs/gemini-helium.yaml submission.yaml`). Non-secret tuning knobs live under `env:` (`ENABLE_PLAN_VERIFY`, `ENABLE_DOMAIN_GUIDANCE`, `MAX_FIX_ROUNDS`, `PLAN_TIME_SHARE`, `VERIFY_TIME_SHARE`, `COMPACT_AT_TOKENS`, `MAX_OUTPUT_TOKENS`, `REASONING_EFFORT`).

## 10. Official Evaluation Methodology & Reproducibility
Official Stage-1/Stage-2 evaluation requires a **Linux/WSL2/Docker host** (**6+ CPUs, 16.25+ GB Docker VM RAM, ~10 GB base images + ~17 GB per MCP world image**), **`uv`**, **Harbor `0.20.0`**, gated **Hugging Face read access** (`google/physical-engineerings-last-exam`), and model proxy credentials (or a local open-weight model documented in the Writeup).

```bash
# 1. Read-only preflight check (verifies OS, CPU, RAM, disk, Docker, uv, Harbor, LF endings, external env):
bash scripts/run_official_eval.sh /path/to/external/local.env --preflight-only

# 2. Turnkey official evaluation on a supported Linux/Docker VM:
bash scripts/run_official_eval.sh /path/to/external/local.env
```

See [docs/LINUX_VM_EVAL_GUIDE.md](docs/LINUX_VM_EVAL_GUIDE.md) for a step-by-step beginner-friendly Ubuntu 22.04/24.04 setup, Hugging Face access, Vertex AI proxy / judge config, smoke-test, recovery (`--regrade`), and final `kit check` walkthrough.

Stage 2 scores finalists across **3 runs × 56 hidden tasks (168 runs)** and ranks systems by mean score on the **performance–cost Pareto frontier** above **`0.138`**.

## 11. Actual Verified Results vs Pending Evaluation
- **GitHub Actions Linux CI (PASSED):** [Run `53122998068`](https://github.com/mshahzaib101-tech/Google-PLE-Agent-Harness/actions/runs/53122998068) on commit `bf328618a4ea4e0058c44989dc4a0b97b6cb43ed` passed on both **Python 3.12** and **Python 3.13** — `pytest -v` (`30/30`), official Linux `python -m kit models` & `python -m kit validate` (pinned to `google-research/ple@40357c967e22240509792623c54ffd4a61e044d3`), headless 14-cell notebook execution, and LF line-ending checks.
- **Verified Local Checks (`30/30` passed in `25.92s`):** Unit tests across all 4 domains, 12-model registry/pricing parity (`40357c967e22240509792623c54ffd4a61e044d3`), `kit.spec` validation on all 7 YAML configs (`scripts/check_submission.py`), 0 secret hits, 0 CRLF files, 0 symlinks, and **4 live WebSocket Protocol v1 E2E tests** (single-worker, multi-role `Plan→Work→Verify→Fix` w/ Claude `cache_control`, official-mirrored Streamable-HTTP SSE MCP roundtrip, and `cancel` → `done`).
- **Verified Kaggle Notebook Execution:** Version 2 of 2 succeeded on Kaggle CPU (`19.5s`, `14 cells`, `12 models`, `gemini-4-hydrogen`, `gemini-helium`, `Gate check: PASS`, zero errors).
- **Kaggle Writeup Status:** **`Submitted!`** at [new-writeup-1797871176371](https://www.kaggle.com/competitions/physical-engineerings-last-exam/writeups/new-writeup-1797871176371) (`6/6` checklist, `1,003 / 2,000` words, editable until **Jan 6, 2027 at 4:59 AM GMT+5**).
- **Official 29-Task Benchmark Evaluation (`eval/run.py` & `artifacts/`):** **NOT RUN** (blocked on Linux/Docker/WSL2 host, `uv`, Harbor `0.20.0`, gated `HF_TOKEN`, and model proxy credentials). **Zero benchmark scores or `artifacts/` have been fabricated.** Do *not* interpret `30/30` unit tests as official benchmark scores.

## 12. Limitations
- No official `eval/run.py` dev-set scores or `artifacts/` committed yet.
- `gemini-helium` pricing uses published Google API rates pending confirmation on the pinned Kaggle thread.
- Local Windows 10 host (i5-6300U, 2C/4T, 7.89 GB RAM) cannot run Harbor/Docker world images.

## 13. Author, License & Citation
- **Author:** Shahzaib (`mshahzaib101-tech` / Kaggle: `mshahzaibali`)
- **License:** Apache License 2.0 ([LICENSE](LICENSE)) for code; CC BY 4.0 for writeup & documentation.
- **Citation:** Rujun Han et al., *PLE: Physical-Engineering's Last Exam*, [arXiv:2610.30537](https://arxiv.org/abs/2610.30537) (2026); Google – Agent Harness on Physical-Engineering's Last Exam, Kaggle (2026).
