# Praxis-PLE Agent Harness

> **Google – Agent Harness on Physical-Engineering's Last Exam (PLE)**  
> An original, domain-aware, hard-gate-verified autonomous engineering agent harness implementing the official `google-research/ple` WebSocket serve protocol v1.

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-2EA44F.svg)](LICENSE)
[![Protocol: PLE v1](https://img.shields.io/badge/Protocol-PLE_Serve_v1-009FDB.svg)](https://github.com/google-research/ple)
[![Default Model](https://img.shields.io/badge/Default_Model-gemini--4--hydrogen-FBBF24.svg)](submission.yaml)

> **Engineering Safety Notice:** AI-generated engineering calculations, drawings, memos, and CAD/IFC outputs are **not certified** for real-world construction, permitting, or operation without review and stamping by a licensed Professional Engineer (PE/SE).

---

## Key Architecture Highlights

1. **Multi-Role Hard-Gate Workflow (`src/agent/orchestrator.py`):**
   - **Phase 1 — Planner (8% time, read-only):** Maps workspace files, extracts exact deliverable paths/formats, and logs hard safety/feasibility constraints (`G=1` gate).
   - **Phase 2 — Worker (compute-first):** Executes all engineering calculations via Python inside the isolated task container, persists deliverables early, and maintains an in-memory **Engineering State Ledger**.
   - **Phase 3 — Independent PE Verifier (20% time, fresh context):** Re-opens deliverables on disk, validates formats (`.py`, `.zip`, `.xlsx`, `.docx`, `.pdf`, `.ifc`, `.json`), checks hard constraints, and returns actionable numbered gaps for up to 2 fix rounds.
   - **Adaptive Fast Mode:** Automatically skips plan/verify overhead on short smoke/MCP checks (`< 600s`).

2. **Four Engineering Domain Toolkits (`src/tools/domains/`):**
   - **Structural:** Load-path equilibrium, diaphragm unit shear/chord force, DCR checks, ASCE 7/AISC/AISI checklist.
   - **Civil & Geotechnical:** Bearing/settlement references, broad-crested weir flow, FoS, Proctor compaction acceptance, estimate row reconciliation.
   - **Electrical:** Exact AC voltage-drop (1Φ/3Φ with reactance & PF), NEC ampacity derating, PV/interconnection checklist, Division 26 specs.
   - **Mechanical / MEP / Fire:** Hydronic GPM & pipe velocity, 25-year NPV/LCC cash-flow helpers, LES `D*/dx` mesh ratio, clash-free IFC4 checks.
   - **100% Fair-Play Compliant:** Detects disciplines purely from generic prompt vocabulary—no task-ID branching, no hard-coded answers, no reading of graders or `artifacts/`.

3. **All 12 Google-Sponsored Models & Fixed Pareto Pricing (`src/models/`):**
   - Synced with `google-research/ple` commit `40357c967e` (2026-12-22), including **`google-cloud/gemini-helium`**.
   - Ready to switch via `configs/*.yaml` with zero code changes.
   - Provider-quirk safe guards verified against `google-research/ple/docs/models.md`: Gemini `xhigh` effort for Neon/Hydrogen/Helium (`max` → `xhigh`) and `high` for Argon/Carbon (`max`/`xhigh` → `high`, never `thinkingBudget`), Claude explicit ephemeral `cache_control` breakpoints and signed thinking-block preservation, Responses API fallback for GPT-6 local runs, automatic `max_completion_tokens` → `max_tokens` adaptation.
   - Live token and fixed-rate USD cost tracking per phase and per task.

4. **Dynamic MCP Server Discovery (`src/tools/mcp_registry.py`):**
   - Exposes small MCP catalogs directly (`<= 128` tools and `<= 40 KB` schema JSON) and automatically switches large catalogs to ranked `mcp_find` + `mcp_call` search proxy.

5. **Two-Stage Context Compaction (`src/agent/compaction.py`):**
   - Stage 1 trims old already-read tool outputs; Stage 2 summarizes older turns while preserving Claude thinking signatures **and** re-injecting the live `EngineeringLedger`.

---

## Repository Layout

```text
Google-PLE-Agent-Harness/
├── submission.yaml                # Official PLE entry specification (default: gemini-4-hydrogen)
├── serve.py                       # Official WebSocket serve protocol v1 entrypoint
├── taskbridge.py                  # Official Apache-2.0 protocol v1 bridge from google-research/ple
├── requirements.txt               # Minimal pinned container dependencies (openai, websockets)
├── requirements-dev.txt           # Local test & plotting dependencies
├── LICENSE                        # Apache-2.0 (code) — writeup/docs CC BY 4.0
├── PROJECT_STATUS.md              # Honest build, test, and submission-readiness tracker
├── configs/                       # Drop-in profiles for Google-sponsored models
├── src/
│   ├── agent/                     # Orchestrator, prompts, two-stage compaction
│   ├── models/                    # 12-model fixed-pricing registry & resilient SSE client
│   ├── tools/                     # Container tools, MCP registry, ledger, 4 domain toolkits
│   ├── verification/              # Artifact format validator, unit checker, G-gate evaluator
│   └── evaluation/                # Exact PLE scoring formula, Pareto frontier, JSONL logger
├── tests/                         # Unit + official kit.spec + live WebSocket E2E tests
├── notebooks/                     # Kaggle companion notebook
├── scripts/                       # Figure generator, notebook builder, pre-submission checker
├── docs/                          # Architecture deep-dive
├── reports/                       # Stage-1 Kaggle writeup draft & generated figures
├── logs/                          # Local experiment logs (gitignored)
└── artifacts/                     # MUST be populated by official `eval/run.py` on Docker/WSL2
```

---

## Quick Start (Local Validation & Unit/E2E Tests)

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -v
python scripts/check_submission.py
python scripts/generate_figures.py
```

## Official Evaluation & Artifact Generation (Requires Docker + WSL2 + HF Access)

Per `google-research/ple`, generating real `artifacts/` for the 29 public dev tasks requires **Docker**, **Harbor 0.20.0**, a gated **Hugging Face token** (`google/physical-engineerings-last-exam`), and a model proxy (`kit/model_proxy`) or local API endpoint:

```bash
# Inside WSL2 / Linux with Docker running:
git clone https://github.com/google-research/ple.git
cd ple
uv tool install harbor==0.20.0 --with websockets
export HF_TOKEN=<your-hf-read-token>

# Validate harness build, connectivity, smoke task, and MCP check:
uv run python -m kit check /path/to/Google-PLE-Agent-Harness

# Run all 29 public dev tasks and export official artifacts/:
uv run python eval/run.py /path/to/Google-PLE-Agent-Harness --env-file local.env

# Verify artifacts/ before committing:
uv run python -m kit artifacts /path/to/Google-PLE-Agent-Harness
```

## Switching Foundation Models

Copy any profile from `configs/` over `submission.yaml`:

- `configs/gemini-4-hydrogen.yaml` (default — $1.50 / $7.50 / $0.075 cached per 1M, `xhigh`)
- `configs/gemini-helium.yaml` ($1.50 / $7.50 / $0.075 cached per 1M API tier, `xhigh` — added 2026-12-22)
- `configs/gemini-4-argon.yaml` ($4.00 / $20.00 / $0.20 cached per 1M, `high`)
- `configs/claude-opus-5-5.yaml` ($4.00 / $20.00 / $0.20 cached per 1M, `max`)
- `configs/glm-5.2.yaml` ($1.40 / $4.40 / $0.14 cached per 1M, `max`)
- `configs/gpt-oss-120b.yaml` ($0.09 / $0.36 per 1M — lowest cost tier, `high`)

## License & Citation

- **Software & harness code:** Apache License 2.0 (`LICENSE`).
- **Writeup & documentation:** CC BY 4.0.
- **PLE Benchmark Citation:**
  > Rujun Han et al., *PLE: Physical-Engineering's Last Exam*, arXiv:2610.30537 (2026).  
  > Google – Agent Harness on Physical-Engineering's Last Exam, Kaggle (2026).
