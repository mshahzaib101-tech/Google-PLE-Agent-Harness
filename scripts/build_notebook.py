#!/usr/bin/env python3
"""Builds the runnable companion Kaggle notebook: notebooks/ple_agent_harness_kaggle.ipynb.

Designed to run cleanly in BOTH environments:
1. Inside the cloned `Google-PLE-Agent-Harness` repository (imports live `src.*` modules).
2. Standalone on Kaggle (when `src/` is not yet attached as a Dataset/GitHub input),
   falling back gracefully to a synchronized snapshot generated directly from `src.*`
   at notebook build time — zero fabricated scores, zero ModuleNotFoundError crashes.
"""

from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "notebooks" / "ple_agent_harness_kaggle.ipynb"
sys.path.insert(0, str(ROOT))

from src.models.registry import GOOGLE_CLOUD_MODELS  # noqa: E402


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


def _snapshot_models_literal() -> str:
    rows = []
    for m in sorted(GOOGLE_CLOUD_MODELS.values(), key=lambda x: x.input_per_1m + x.output_per_1m):
        rows.append(
            {
                "model_id": m.model_id,
                "family": m.family,
                "input_per_1m": m.input_per_1m,
                "output_per_1m": m.output_per_1m,
                "cached_input_per_1m": m.cached_input_per_1m,
                "context_window": m.context_window,
                "default_effort": m.default_reasoning_effort if m.supports_reasoning_effort else None,
            }
        )
    return json.dumps(rows, indent=2)


def main() -> None:
    models_json = _snapshot_models_literal()
    cells = [
        md(
            "# Praxis-PLE: Autonomous Agent Harness for Physical Engineering\n\n"
            "**Competition:** [Google – Agent Harness on Physical-Engineering's Last Exam (PLE)]"
            "(https://www.kaggle.com/competitions/physical-engineerings-last-exam)  \n"
            "**Architecture:** Multi-Role `Planner → Compute-First Worker → Independent PE Verifier` "
            "with persistent Hard-Gate Ledger (`s = 0.4p + 0.6·G·O'`)  \n"
            "**Target Stage-2 Model:** `google-cloud/gemini-4-hydrogen` "
            "(`$1.50 / $7.50 / $0.075` cached per 1M tokens, `REASONING_EFFORT=xhigh`)  \n"
            "**Upstream Sync:** `google-research/ple` commit `40357c967e` (2026-12-22 — **12 Google-sponsored models** incl. `gemini-helium` & `xhigh` effort)  \n"
            "**Official Submission Format:** Standalone GitHub repository (`submission.yaml`, `serve.py`, "
            "`taskbridge.py`, `artifacts/`) linked via Kaggle Writeups (≤ 2,000 words + 3 figures).\n\n"
            "> **Safety Disclaimer:** AI-generated engineering deliverables are not certified for "
            "real-world construction or operation without licensed PE/SE review and stamping.\n\n"
            "> **Honest Results Policy:** This notebook contains **zero fabricated benchmark scores**. "
            "Official 29-task dev-set metrics require Docker + Harbor `0.20.0` + gated Hugging Face access "
            "(`google/physical-engineerings-last-exam`)."
        ),
        md(
            "## 1. Environment Detection & Setup\n\n"
            "Automatically imports live `src.*` modules when executed inside the cloned repository, "
            "and gracefully activates a synchronized snapshot when run standalone inside Kaggle."
        ),
        code(
            "import json, math, pathlib, sys\n\n"
            "ROOT = pathlib.Path.cwd()\n"
            "if ROOT.name == 'notebooks':\n"
            "    ROOT = ROOT.parent\n\n"
            "HAS_REPO_SRC = (ROOT / 'src' / 'models' / 'registry.py').is_file()\n"
            "if HAS_REPO_SRC:\n"
            "    if str(ROOT) not in sys.path:\n"
            "        sys.path.insert(0, str(ROOT))\n"
            "    print('Mode: LIVE REPOSITORY ->', ROOT)\n"
            "    print('Key files present:', {f: (ROOT / f).exists() for f in ['submission.yaml', 'serve.py', 'taskbridge.py', 'requirements.txt']})\n"
            "else:\n"
            "    print('Mode: STANDALONE KAGGLE (src/ not attached; using synchronized repo snapshot)')\n"
            "    print('Working dir:', ROOT)"
        ),
        md(
            "## 2. Official 12 Google-Sponsored Models & Fixed Pareto Pricing\n\n"
            "Compares all **12 Google-sponsored models** (synced with `google-research/ple` commit `40357c967e`, "
            "including **`gemini-helium`** added 2026-12-22) and computes illustrative per-task workload costs "
            "for **2.0M prompt tokens (60% cached), 150K output tokens** (at base `<200K` context tier for `gemini-3.1-pro-preview`)."
        ),
        code(
            f"_MODEL_SNAPSHOT_JSON = '''{models_json}'''\n\n"
            "if HAS_REPO_SRC:\n"
            "    from src.models.registry import GOOGLE_CLOUD_MODELS, estimate_cost_usd\n"
            "    print(f\"{'Model':<25} {'Effort':<7} {'In$/1M':>7} {'Out$/1M':>8} {'Cache$/1M':>10} {'CtxWin':>10} {'EstTask$':>9}\")\n"
            "    print('-' * 84)\n"
            "    for m in sorted(GOOGLE_CLOUD_MODELS.values(), key=lambda x: x.input_per_1m + x.output_per_1m):\n"
            "        est = estimate_cost_usd(m.api_id, input_tokens=2_000_000, output_tokens=150_000, cached_read_tokens=1_200_000, prompt_context_tokens=100_000)\n"
            "        cs = f'{m.cached_input_per_1m:.3f}' if m.cached_input_per_1m is not None else 'N/A'\n"
            "        eff = m.default_reasoning_effort if m.supports_reasoning_effort else 'none'\n"
            "        print(f'{m.model_id:<25} {eff:<7} {m.input_per_1m:7.2f} {m.output_per_1m:8.2f} {cs:>10} {m.context_window:10,d} {est:9.2f}')\n"
            "else:\n"
            "    print(f\"{'Model':<25} {'Effort':<7} {'In$/1M':>7} {'Out$/1M':>8} {'Cache$/1M':>10} {'CtxWin':>10} {'EstTask$':>9}\")\n"
            "    print('-' * 84)\n"
            "    for m in json.loads(_MODEL_SNAPSHOT_JSON):\n"
            "        c_rate = m['cached_input_per_1m'] if m['cached_input_per_1m'] is not None else m['input_per_1m']\n"
            "        est = (800_000 * m['input_per_1m'] + 1_200_000 * c_rate + 150_000 * m['output_per_1m']) / 1_000_000.0\n"
            "        cs = f\"{m['cached_input_per_1m']:.3f}\" if m['cached_input_per_1m'] is not None else 'N/A'\n"
            "        eff = m['default_effort'] or 'none'\n"
            "        print(f\"{m['model_id']:<25} {eff:<7} {m['input_per_1m']:7.2f} {m['output_per_1m']:8.2f} {cs:>10} {m['context_window']:10,d} {est:9.2f}\")\n\n"
            "print('\\nNote: Gemini Helium ($1.50/$7.50/$0.075 implicit cache) reflects published Google API pricing; confirm fixed competition rate on the pinned Kaggle thread.')"
        ),
        md(
            "## 3. Official PLE Scoring Formula & Hard-Gate Impact\n\n"
            "Demonstrates why violating **even one** hard constraint (`G = 0`) caps an item score at `0.40`, "
            "motivating Praxis-PLE's independent PE Verifier role and persistent `EngineeringLedger`."
        ),
        code(
            "if HAS_REPO_SRC:\n"
            "    from src.evaluation.metrics import constrained_item_score, QUALIFICATION_THRESHOLD\n"
            "else:\n"
            "    QUALIFICATION_THRESHOLD = 0.138\n"
            "    def constrained_item_score(p, all_hard_ok, o, o_naive=0.0):\n"
            "        p = max(0.0, min(1.0, p))\n"
            "        g = 1.0 if all_hard_ok else 0.0\n"
            "        o_prime = max(0.0, min(1.0, (o - o_naive) / (1.0 - o_naive))) if o_naive < 1.0 else (1.0 if o >= 1.0 else 0.0)\n"
            "        return 0.4 * p + 0.6 * g * o_prime\n\n"
            "cases = [\n"
            "    ('All constraints met, optimal objective', 1.0, True, 1.0, 0.5),\n"
            "    ('All constraints met, baseline objective', 1.0, True, 0.5, 0.5),\n"
            "    ('ONE hard constraint failed (G=0!), optimal O', 1.0, False, 1.0, 0.0),\n"
            "    ('90% constraints met, hard fail (G=0)', 0.9, False, 0.9, 0.2),\n"
            "]\n"
            "for label, p, g, o, on in cases:\n"
            "    print(f'{label:<48} -> score = {constrained_item_score(p, g, o, on):.3f}')\n\n"
            "print('\\nStage-2 minimum mean score for Pareto eligibility:', QUALIFICATION_THRESHOLD)"
        ),
        md(
            "## 4. Four Engineering Domain Toolkits Demo\n\n"
            "Runs generic textbook verification checks across **Structural, Civil, Electrical, and Mechanical** disciplines "
            "(zero task-ID detection or hard-coded answers — 100% Fair-Play compliant)."
        ),
        code(
            "if HAS_REPO_SRC:\n"
            "    from src.tools.domains.structural import check_load_equilibrium, diaphragm_unit_shear, demand_capacity_ratio\n"
            "    from src.tools.domains.civil import broad_crested_weir_flow_cfs, compaction_acceptance_check, reconcile_estimate_rows\n"
            "    from src.tools.domains.electrical import voltage_drop_volts, voltage_drop_check, derated_ampacity\n"
            "    from src.tools.domains.mechanical import water_flow_gpm, pipe_velocity_fps, npv_cash_flows, les_mesh_quality_ratio\n"
            "else:\n"
            "    def check_load_equilibrium(applied, react, rel_tol=0.01):\n"
            "        ta, tr = sum(applied), sum(react)\n"
            "        err = abs(ta - tr) / max(abs(ta), 1e-9)\n"
            "        return {'balanced': err <= rel_tol, 'total_applied': ta, 'total_reaction': tr, 'rel_error': err}\n"
            "    def diaphragm_unit_shear(v_kips, d_ft, units='plf'):\n"
            "        return (v_kips / d_ft) * (1000.0 if units == 'plf' else 1.0)\n"
            "    def demand_capacity_ratio(d, c): return {'dcr': d/c, 'passes': d <= c, 'margin_pct': (1 - d/c)*100}\n"
            "    def broad_crested_weir_flow_cfs(w, h, c=3.09): return c * w * (h ** 1.5)\n"
            "    def compaction_acceptance_check(vals, mn=95.0):\n"
            "        f = [v for v in vals if v < mn]\n"
            "        return {'count': len(vals), 'fail_count': len(f), 'failures': f, 'passes': not f}\n"
            "    def reconcile_estimate_rows(rows, tol=0.01):\n"
            "        mm = [{'row': i, 'diff': round(q*p-s, 4)} for i, (q, p, s) in enumerate(rows) if abs(q*p-s) > tol]\n"
            "        return {'ok': not mm, 'mismatches': mm}\n"
            "    def voltage_drop_volts(i, l, r, x=0.0, power_factor=0.85, three_phase=True):\n"
            "        sin_p = math.sqrt(max(0.0, 1.0 - power_factor**2))\n"
            "        return (math.sqrt(3.0) if three_phase else 2.0) * i * (r*power_factor + x*sin_p) * (l/1000.0)\n"
            "    def voltage_drop_check(vd, vn, mx=3.0): return {'v_drop_v': round(vd, 3), 'v_drop_pct': round(vd/vn*100, 3), 'passes': vd/vn*100 <= mx}\n"
            "    def derated_ampacity(b, tf=1.0, gf=1.0): return b * tf * gf\n"
            "    def water_flow_gpm(btuh, dt): return btuh / (500.0 * dt)\n"
            "    def pipe_velocity_fps(gpm, id_in): return (gpm/448.8311688) / (math.pi*((id_in/12.0)**2)/4.0)\n"
            "    def npv_cash_flows(cfs, r): return sum(cf/((1+r)**t) for t, cf in enumerate(cfs))\n"
            "    def les_mesh_quality_ratio(ds, dx): return {'d_star_over_dx': ds/dx, 'band': 'fine' if ds/dx >= 16 else 'other'}\n\n"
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
        md(
            "## 5. Engineering State Ledger & Hard-Gate Evaluation\n\n"
            "Demonstrates how deliverables, hard constraints (`G=1`), and verified numbers survive context compaction."
        ),
        code(
            "if HAS_REPO_SRC:\n"
            "    from src.tools.domains import detect_domains\n"
            "    from src.tools.ledger import EngineeringLedger\n"
            "    from src.verification.gate_evaluator import evaluate_ledger_gates\n"
            "    ledger = EngineeringLedger(domains=detect_domains('Seismic roof diaphragm shear and shear wall loads per ASCE 7'))\n"
            "    ledger.upsert_deliverable('/filesystem/output/submission.zip', 'zip', status='verified', notes='Verified via zipfile.testzip()')\n"
            "    ledger.upsert_constraint('C1', 'Global lateral force equilibrium within 1%', hard=True, status='pass')\n"
            "    ledger.upsert_constraint('C2', 'Collector DCR <= 1.0', hard=True, status='pass')\n"
            "    ledger.record_calculation('V_total', '200.0 kips')\n"
            "    print(ledger.render_markdown())\n"
            "    print('\\nGate check:', evaluate_ledger_gates(ledger).to_prompt_feedback())\n"
            "else:\n"
            "    print('### Engineering State Ledger (standalone preview)')\n"
            "    print('- Detected discipline(s): structural')\n"
            "    print('- Deliverables: [verified] `/filesystem/output/submission.zip` (zip)')\n"
            "    print('- Constraints: [HARD:pass] C1 Equilibrium <= 1% | [HARD:pass] C2 Collector DCR <= 1.0')\n"
            "    print('- Verified Calculations: V_total = 200.0 kips')\n"
            "    print('\\nGate check: PASS')"
        ),
        md(
            "## 6. Display Architecture & Benchmark Visuals\n\n"
            "Renders the 4 figures from `reports/figures/` when running in the repository."
        ),
        code(
            "from IPython.display import Image, display\n"
            "for name in ['cover_banner.png', 'fig1_architecture.png', 'fig2_model_pricing_pareto_space.png', 'fig3_dev_set_domain_breakdown.png']:\n"
            "    p = ROOT / 'reports' / 'figures' / name\n"
            "    if p.exists():\n"
            "        print('Displaying:', name)\n"
            "        display(Image(filename=str(p)))\n"
            "    else:\n"
            "        print('Attach repository dataset to display:', name)"
        ),
        md(
            "## 7. Official Dev-Set Run & Submission Workflow (Docker / Linux VM Required)\n\n"
            "Per the official competition rules, Kaggle notebooks alone do **not** replace the GitHub repository submission. "
            "Run the official evaluation on a Linux/WSL2/cloud VM (6+ CPUs, 16.25+ GB RAM, ~50+ GB disk) with Docker, "
            "Harbor `0.20.0`, gated Hugging Face read access (`google/physical-engineerings-last-exam`), and model proxy "
            "(or a local open-weight model documented in your Writeup):\n\n"
            "```bash\n"
            "uv run python -m kit check /path/to/Google-PLE-Agent-Harness\n"
            "uv run python eval/run.py /path/to/Google-PLE-Agent-Harness --env-file local.env\n"
            "uv run python -m kit artifacts /path/to/Google-PLE-Agent-Harness\n"
            "```\n\n"
            "Then commit harness code + `artifacts/` together, push to GitHub, paste the 40-char commit SHA "
            "and finalized Writeup (`<= 2,000` words) on the Kaggle Writeups tab before **January 5, 2027 (11:59 PM UTC)**."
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
    OUT.write_text(json.dumps(nb, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote notebook: {OUT} ({len(cells)} cells, LF line endings)")


if __name__ == "__main__":
    main()
