#!/usr/bin/env python3
"""Builds the runnable companion Kaggle notebook: notebooks/ple_agent_harness_kaggle.ipynb."""

from __future__ import annotations

import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "notebooks" / "ple_agent_harness_kaggle.ipynb"


def md(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": text.splitlines(keepends=True)}


def code(text: str) -> dict:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": text.splitlines(keepends=True),
    }


def main() -> None:
    cells = [
        md(
            "# Praxis-PLE: Autonomous Agent Harness for Physical-Engineering's Last Exam\n\n"
            "**Competition:** [Google – Agent Harness on Physical-Engineering's Last Exam (PLE)]"
            "(https://www.kaggle.com/competitions/physical-engineerings-last-exam)  \n"
            "**Architecture:** Multi-Role `Planner → Compute-First Worker → Independent PE Verifier` "
            "with persistent Hard-Gate Ledger (`s = 0.4p + 0.6·G·O'`)  \n"
            "**Target Stage-2 Model:** `google-cloud/gemini-4-hydrogen` (`$1.50 / $7.50 / $0.075` cached per 1M tokens)  \n"
            "**Official Submission Format:** Standalone GitHub repository (`submission.yaml`, `serve.py`, "
            "`taskbridge.py`, `artifacts/`) linked via Kaggle Writeups (≤ 2,000 words + 3 figures).\n\n"
            "> **Safety Disclaimer:** AI-generated engineering deliverables are not certified for "
            "real-world construction or operation without licensed PE/SE review and stamping."
        ),
        md("## 1. Setup & Environment Check\n\nLoads the Praxis-PLE modules (works both locally and when uploaded/cloned inside a Kaggle notebook)."),
        code(
            "import os, sys, pathlib, math\n\n"
            "ROOT = pathlib.Path.cwd()\n"
            "if ROOT.name == 'notebooks':\n"
            "    ROOT = ROOT.parent\n"
            "sys.path.insert(0, str(ROOT))\n"
            "print('Project root:', ROOT)\n"
            "print('Key files present:', {f: (ROOT / f).exists() for f in ['submission.yaml', 'serve.py', 'taskbridge.py', 'requirements.txt']})"
        ),
        md("## 2. Official 12 Google-Sponsored Models & Fixed Pareto Pricing\n\nCompares the verified 12 Google-sponsored models (synced with `google-research/ple` commit `40357c967e`, including `gemini-helium` added 2026-12-22) and illustrative per-task workload costs (2.0M prompt tokens with 60% cached, 150K output tokens)."),
        code(
            "from src.models.registry import GOOGLE_CLOUD_MODELS, estimate_cost_usd\n\n"
            "rows = []\n"
            "for m in sorted(GOOGLE_CLOUD_MODELS.values(), key=lambda x: x.input_per_1m + x.output_per_1m):\n"
            "    est = estimate_cost_usd(m.api_id, input_tokens=2_000_000, output_tokens=150_000, cached_read_tokens=1_200_000, prompt_context_tokens=100_000)\n"
            "    rows.append((m.model_id, m.family, m.input_per_1m, m.output_per_1m, m.cached_input_per_1m, m.context_window, est))\n\n"
            "print(f\"{'Model':<25} {'In$/1M':>7} {'Out$/1M':>8} {'Cache$/1M':>10} {'CtxWin':>10} {'EstTask$':>9}\")\n"
            "print('-' * 76)\n"
            "for mid, fam, ip, op, cp, ctx, est in rows:\n"
            "    cs = f'{cp:.3f}' if cp is not None else 'N/A'\n"
            "    print(f'{mid:<25} {ip:7.2f} {op:8.2f} {cs:>10} {ctx:10,d} {est:9.2f}')\n"
            "print('\\nNote: Gemini Helium ($1.50/$7.50/$0.075) reflects published API pricing; confirm pinned Kaggle rate thread.')"
        ),
        md("## 3. Official PLE Scoring Formula & Hard-Gate Impact\n\nDemonstrates why breaking **even one** hard constraint (`G = 0`) caps a task item score at `0.40`, motivating Praxis-PLE's independent PE Verifier role."),
        code(
            "from src.evaluation.metrics import constrained_item_score, pareto_frontier, RunPoint, QUALIFICATION_THRESHOLD\n\n"
            "cases = [\n"
            "    ('All constraints met, optimal objective', 1.0, True, 1.0, 0.5),\n"
            "    ('All constraints met, baseline objective', 1.0, True, 0.5, 0.5),\n"
            "    ('ONE hard constraint failed (G=0!), optimal O', 1.0, False, 1.0, 0.0),\n"
            "    ('90% constraints met, hard fail (G=0)', 0.9, False, 0.9, 0.2),\n"
            "]\n"
            "for label, p, g, o, on in cases:\n"
            "    print(f'{label:<48} -> score = {constrained_item_score(p, g, o, on):.3f}')\n\n"
            "print('\\nStage-2 minimum score for Pareto eligibility:', QUALIFICATION_THRESHOLD)"
        ),
        md("## 4. Four Engineering Domain Toolkits Demo\n\nRuns textbook verification helpers across Structural, Civil, Electrical, and Mechanical disciplines (purely generic engineering checks — zero task-specific hard-coding)."),
        code(
            "from src.tools.domains import detect_domains\n"
            "from src.tools.domains.structural import check_load_equilibrium, diaphragm_unit_shear, demand_capacity_ratio\n"
            "from src.tools.domains.civil import broad_crested_weir_flow_cfs, compaction_acceptance_check, reconcile_estimate_rows\n"
            "from src.tools.domains.electrical import voltage_drop_volts, voltage_drop_check, derated_ampacity\n"
            "from src.tools.domains.mechanical import water_flow_gpm, pipe_velocity_fps, npv_cash_flows, les_mesh_quality_ratio\n\n"
            "print('--- STRUCTURAL ---')\n"
            "print('Equilibrium:', check_load_equilibrium([120.0, 80.0], [100.0, 100.0]))\n"
            "print('Unit shear (plf):', diaphragm_unit_shear(30.0, 60.0, 'plf'))\n"
            "print('DCR:', demand_capacity_ratio(0.85, 1.0))\n\n"
            "print('\\n--- CIVIL ---')\n"
            "print('Weir Q (cfs):', round(broad_crested_weir_flow_cfs(20.0, 1.5), 2))\n"
            "print('Compaction audit:', compaction_acceptance_check([96.1, 95.4, 93.8], 95.0))\n"
            "print('Estimate audit:', reconcile_estimate_rows([(10, 25.0, 250.0), (5, 100.0, 490.0)]))\n\n"
            "print('\\n--- ELECTRICAL ---')\n"
            "vd = voltage_drop_volts(200.0, 250.0, 0.062, 0.044, power_factor=0.85, three_phase=True)\n"
            "print('Voltage drop check (480V):', voltage_drop_check(vd, 480.0, 3.0))\n"
            "print('Derated ampacity (A):', round(derated_ampacity(310.0, 0.88, 0.80), 2))\n\n"
            "print('\\n--- MECHANICAL ---')\n"
            "gpm = water_flow_gpm(1_000_000.0, 10.0)\n"
            "print(f'Hydronic flow: {gpm:.1f} GPM | 4\" Sch40 velocity: {pipe_velocity_fps(gpm, 4.026):.2f} ft/s')\n"
            "print('NPV (10% discount):', round(npv_cash_flows([-100.0, 60.0, 60.0], 0.10), 2))\n"
            "print('LES mesh ratio:', les_mesh_quality_ratio(1.6, 0.1))"
        ),
        md("## 5. Engineering State Ledger & Hard-Gate Evaluation\n\nShows how the harness tracks deliverables, hard constraints, and verified calculations across context compaction."),
        code(
            "from src.tools.ledger import EngineeringLedger\n"
            "from src.verification.gate_evaluator import evaluate_ledger_gates\n\n"
            "ledger = EngineeringLedger(domains=detect_domains('Seismic roof diaphragm shear and shear wall loads per ASCE 7'))\n"
            "ledger.upsert_deliverable('/filesystem/output/submission.zip', 'zip', status='verified', notes='Verified via zipfile.testzip()')\n"
            "ledger.upsert_constraint('C1', 'Global lateral force equilibrium within 1%', hard=True, status='pass')\n"
            "ledger.upsert_constraint('C2', 'Collector DCR <= 1.0', hard=True, status='pass')\n"
            "ledger.record_calculation('V_total', '200.0 kips')\n"
            "print(ledger.render_markdown())\n"
            "print('\\nGate check:', evaluate_ledger_gates(ledger).to_prompt_feedback())"
        ),
        md("## 6. Display Architecture & Benchmark Visuals\n\nRenders the figures generated by `scripts/generate_figures.py`."),
        code(
            "from IPython.display import Image, display\n"
            "for name in ['cover_banner.png', 'fig1_architecture.png', 'fig2_model_pricing_pareto_space.png', 'fig3_dev_set_domain_breakdown.png']:\n"
            "    p = ROOT / 'reports' / 'figures' / name\n"
            "    if p.exists():\n"
            "        print('Displaying:', name)\n"
            "        display(Image(filename=str(p)))\n"
            "    else:\n"
            "        print('Run scripts/generate_figures.py to generate:', name)"
        ),
        md(
            "## 7. Next Step: Official Dev-Set Run (Docker / WSL2 Required)\n\n"
            "Per the official competition rules, Kaggle notebooks alone do not replace the GitHub repository submission. "
            "On a Linux/WSL2 host with Docker, Harbor 0.20.0, a gated Hugging Face read token (`google/physical-engineerings-last-exam`), "
            "and a model proxy or local endpoint:\n\n"
            "```bash\n"
            "uv run python -m kit check /path/to/Google-PLE-Agent-Harness\n"
            "uv run python eval/run.py /path/to/Google-PLE-Agent-Harness --env-file local.env\n"
            "uv run python -m kit artifacts /path/to/Google-PLE-Agent-Harness\n"
            "```\n\n"
            "Then commit code + `artifacts/` together in one Git commit, push to GitHub, and submit the 40-char commit SHA "
            "and `reports/kaggle_writeup.md` on the Kaggle Writeups tab before **January 5, 2027 (11:59 PM UTC)**."
        ),
    ]

    nb = {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.13"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(nb, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote notebook: {OUT} ({len(cells)} cells)")


if __name__ == "__main__":
    main()
