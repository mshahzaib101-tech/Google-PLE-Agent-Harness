# Praxis-PLE Technical Architecture

## 1. Container Execution Model

Per the official `google-research/ple` specification:

- **Build Container (`debian:bookworm`):** Clones the submitted Git commit once, runs `install` with internet access into `/opt/harness/venv` (Python 3.12 via `uv`), strips `.git` and `artifacts/`, and packs `/opt/harness` (`<= 2 GiB` packed).
- **Serve Container (one per task):** Runs `serve.py` as `uid 1000` with read-only root filesystem, 2 CPUs, 4 GB RAM, 512 PIDs, 1 GB `/tmp`, 1 GB `$HOME`, and egress strictly through the competition proxy to the declared `google-cloud/<id>` model endpoint (12 official Google-sponsored models synced to `google-research/ple` commit `40357c967e`, including `gemini-helium` and `xhigh` reasoning effort for Neon/Hydrogen/Helium).
- **Task Container (one per task):** Isolated with **no internet access**, containing the project's CAD/PDF/XLSX/IFC files and optional local Streamable-HTTP MCP servers. Communication occurs strictly via WebSocket Protocol v1 (`exec`, `read_file`, `write_file`, `http`).

## 2. Three-Role Execution Pipeline

1. **Planner (`PLAN_TIME_SHARE = 0.08`, read-only):**
   - Inventories workspace files and MCP tools.
   - Extracts every required deliverable path, format, code edition, and hard constraint.
   - Records structured items into `EngineeringLedger`.
2. **Worker (compute-first):**
   - Executes all quantitative calculations in Python.
   - Writes real binary/office/CAD/code files via standard libraries inside the task container.
   - Maintains the ledger so state survives compaction.
3. **PE Verifier (`VERIFY_TIME_SHARE = 0.20`, fresh context, read-only):**
   - Runs in a fresh conversation to avoid Worker confirmation bias.
   - Receives the original task, the plan, the ledger, automated gate check status (`evaluate_ledger_gates`), and the Worker's summary.
   - Re-opens deliverables on disk, validates integrity, recomputes critical numbers, and outputs `PASS` or numbered gaps for up to `MAX_FIX_ROUNDS = 2`.

Short tasks (`< 600s`, e.g., `kit check` smoke and MCP checks) automatically bypass Planner/Verifier and execute directly in the Worker loop.

## 3. Scoring Alignment (`s = 0.4p + 0.6·G·O'`)

Breaking a single hard constraint flips `G` from `1` to `0`, capping an item's score at `0.40` regardless of objective optimality `O'`. Every architectural choice in Praxis-PLE prioritizes **hard-gate reliability first**:

- Explicit `HARD` constraint entries in `EngineeringLedger`.
- Early draft persistence (files survive timeout or interruption).
- Independent verification & fix loop specifically auditing `G = 1`.
- Graceful `cancel` handling (10-second summary grace window).

## 4. Fair-Play Guarantees

- Zero task-ID detection or branching on dev/test task names.
- Domain classification (`src/tools/domains/`) uses generic textbook discipline keywords only.
- Harness never reads `artifacts/`, graders, reference solutions, or external hosts.
- Zero secrets or API keys anywhere in code, configs, or docs.
- Provider-hosted tools (web search, URL context, remote code execution) are never requested.
