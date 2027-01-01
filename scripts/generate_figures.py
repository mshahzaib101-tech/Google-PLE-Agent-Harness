#!/usr/bin/env python3
"""Generates original publication-grade figures for the Praxis-PLE Kaggle Writeup.

IMPORTANT:
- Figure 1: Original Praxis-PLE system architecture diagram.
- Figure 2: Official 12-model fixed competition pricing landscape (per 1M tokens)
  plus projected 29-dev-task budget scenarios — explicitly labeled as pricing analysis,
  NOT fabricated benchmark scores!
- Figure 3: Official 85-task PLE benchmark composition (29 public dev + 56 hidden test)
  by engineering discipline and grader type, parsed directly from official `dev_set.yaml`.
- Cover banner: Clean high-resolution cover image for Kaggle Writeup Media Gallery.
"""

from __future__ import annotations

import os
import pathlib
import sys
from typing import Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.models.registry import GOOGLE_CLOUD_MODELS

OUT_DIR = ROOT / "reports" / "figures"


def _find_official_dev_set() -> Optional[pathlib.Path]:
    """Resolves official `eval/dev_set.yaml` portably without hardcoded drive paths."""
    candidates: list[pathlib.Path] = []
    env_path = os.environ.get("PLE_REPO_PATH")
    if env_path:
        candidates.append(pathlib.Path(env_path) / "eval" / "dev_set.yaml")
    candidates.extend(
        [
            ROOT / "_official_ple" / "eval" / "dev_set.yaml",
            ROOT.parent / "official-ple-repo" / "ple-main" / "eval" / "dev_set.yaml",
            ROOT.parent / "ple" / "eval" / "dev_set.yaml",
        ]
    )
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


OFFICIAL_DEV_SET = _find_official_dev_set()

# Consistent visual palette
BG = "#0F172A"
PANEL = "#1E293B"
TEXT = "#F8FAFC"
MUTED = "#94A3B8"
ACCENT_BLUE = "#38BDF8"
ACCENT_TEAL = "#2DD4BF"
ACCENT_AMBER = "#FBBF24"
ACCENT_CORAL = "#FB7185"
ACCENT_VIOLET = "#A78BFA"
ACCENT_GREEN = "#4ADE80"


def _draw_box(ax, x, y, w, h, title, subtitle="", fc=PANEL, ec=ACCENT_BLUE, lw=1.6, title_fs=10.5):
    box = mpatches.FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.015,rounding_size=0.02",
        facecolor=fc,
        edgecolor=ec,
        linewidth=lw,
    )
    ax.add_patch(box)
    if subtitle:
        ax.text(x + w / 2, y + h * 0.64, title, color=TEXT, ha="center", va="center", fontsize=title_fs, fontweight="bold")
        ax.text(x + w / 2, y + h * 0.30, subtitle, color=MUTED, ha="center", va="center", fontsize=8.0)
    else:
        ax.text(x + w / 2, y + h / 2, title, color=TEXT, ha="center", va="center", fontsize=title_fs, fontweight="bold")


def _arrow(ax, x1, y1, x2, y2, color=MUTED, label="", lw=1.5):
    ax.annotate(
        "",
        xy=(x2, y2),
        xytext=(x1, y1),
        arrowprops=dict(arrowstyle="-|>", color=color, lw=lw, shrinkA=2, shrinkB=2),
    )
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        ax.text(mx, my + 0.018, label, color=color, ha="center", va="bottom", fontsize=7.5, fontweight="bold")


def make_cover_banner() -> None:
    fig, ax = plt.subplots(figsize=(12.8, 4.8), dpi=180)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # Subtle engineering grid
    for gx in np.linspace(0, 1, 26):
        ax.plot([gx, gx], [0, 1], color="#1E293B", lw=0.6, zorder=0)
    for gy in np.linspace(0, 1, 11):
        ax.plot([0, 1], [gy, gy], color="#1E293B", lw=0.6, zorder=0)

    # Top pill
    pill = mpatches.FancyBboxPatch((0.05, 0.77), 0.43, 0.10, boxstyle="round,pad=0.008,rounding_size=0.025", facecolor="#0C4A6E", edgecolor=ACCENT_BLUE, lw=1.2)
    ax.add_patch(pill)
    ax.text(0.265, 0.82, "GOOGLE KAGGLE  |  PHYSICAL-ENGINEERING'S LAST EXAM", color=ACCENT_BLUE, ha="center", va="center", fontsize=8.8, fontweight="bold")

    ax.text(0.05, 0.56, "Praxis-PLE Agent Harness", color=TEXT, fontsize=31, fontweight="bold", ha="left", va="center")
    ax.text(
        0.05,
        0.38,
        "Domain-Aware, Hard-Gate-Verified Autonomous Engineering\n"
        "for Structural, Civil, Electrical & Mechanical Design Tasks",
        color="#CBD5E1",
        fontsize=13.5,
        ha="left",
        va="center",
        linespacing=1.45,
    )

    badges = [
        ("Plan -> Work -> Verify", ACCENT_BLUE),
        ("G=1 Hard-Gate Ledger", ACCENT_TEAL),
        ("12-Model Pareto Ready", ACCENT_AMBER),
        ("Protocol v1 + MCP", ACCENT_VIOLET),
    ]
    bx = 0.05
    for label, col in badges:
        p = mpatches.FancyBboxPatch((bx, 0.13), 0.21, 0.11, boxstyle="round,pad=0.006,rounding_size=0.02", facecolor=PANEL, edgecolor=col, lw=1.4)
        ax.add_patch(p)
        ax.text(bx + 0.105, 0.185, label, color=col, ha="center", va="center", fontsize=9.2, fontweight="bold")
        bx += 0.228

    fig.tight_layout(pad=0.2)
    fig.savefig(OUT_DIR / "cover_banner.png", dpi=180, facecolor=BG)
    plt.close(fig)


def make_architecture_diagram() -> None:
    fig, ax = plt.subplots(figsize=(13.5, 7.6), dpi=180)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    ax.text(0.5, 0.955, "Figure 1: Praxis-PLE Autonomous Agent Harness Architecture", color=TEXT, ha="center", va="center", fontsize=15.5, fontweight="bold")
    ax.text(0.5, 0.915, "WebSocket Protocol v1  |  Multi-Role Hard-Gate Verification (s = 0.4p + 0.6·G·O')  |  4 Engineering Domains", color=MUTED, ha="center", va="center", fontsize=9.8)

    # Serve Container outer boundary
    outer = mpatches.FancyBboxPatch((0.03, 0.125), 0.655, 0.735, boxstyle="round,pad=0.01,rounding_size=0.025", facecolor="#111827", edgecolor=ACCENT_BLUE, lw=1.8, linestyle="--")
    ax.add_patch(outer)
    ax.text(0.055, 0.835, "Serve Container (uid 1000, read-only /opt/harness, 2 CPU / 4 GB RAM)", color=ACCENT_BLUE, fontsize=9.0, fontweight="bold", ha="left")

    # Orchestrator workflow boxes (padded gaps so borders never touch)
    _draw_box(ax, 0.055, 0.67, 0.175, 0.125, "1. Planner", "Read-only recon (8% time)\nDeliverables & code basis", ec=ACCENT_BLUE)
    _draw_box(ax, 0.270, 0.67, 0.175, 0.125, "2. Worker", "Compute-first Python\nWrite & verify early", ec=ACCENT_TEAL)
    _draw_box(ax, 0.485, 0.67, 0.175, 0.125, "3. PE Verifier", "Fresh context (20% time)\nG=1 hard-gate audit", ec=ACCENT_AMBER)

    _arrow(ax, 0.236, 0.733, 0.264, 0.733, ACCENT_BLUE)
    _arrow(ax, 0.451, 0.733, 0.479, 0.733, ACCENT_TEAL)
    # Fix feedback loop arrow curving cleanly BELOW boxes in open corridor
    ax.annotate(
        "",
        xy=(0.357, 0.652),
        xytext=(0.572, 0.652),
        arrowprops=dict(arrowstyle="-|>", color=ACCENT_CORAL, lw=1.8, connectionstyle="arc3,rad=-0.22"),
    )
    ax.text(0.465, 0.580, "Gap list (up to 2 fix rounds)", color=ACCENT_CORAL, ha="center", va="center", fontsize=8.3, fontweight="bold")

    # Middle layer: Ledger + Compaction + Domain Modules
    _draw_box(ax, 0.055, 0.40, 0.175, 0.125, "Engineering Ledger", "Deliverables, constraints,\ncalcs w/ units, assumptions", ec=ACCENT_VIOLET)
    _draw_box(ax, 0.270, 0.40, 0.175, 0.125, "Context Compactor", "2-stage trim + summary\nKeeps Claude cache & sigs", ec=ACCENT_VIOLET)
    _draw_box(ax, 0.485, 0.40, 0.175, 0.125, "Domain Modules", "Structural | Civil\nElectrical | Mechanical", ec=ACCENT_GREEN)

    # Bottom layer inside Serve Container (positioned to align with external targets — zero crossings!)
    _draw_box(ax, 0.055, 0.185, 0.280, 0.130, "taskbridge.py + MCP Registry", "WebSocket v1 client, direct/proxy\nmcp_find + mcp_call, cancel grace", ec=ACCENT_TEAL)
    _draw_box(ax, 0.375, 0.185, 0.285, 0.130, "ResilientModelClient", "Streaming SSE, retries, quirk guards,\ncache marks & live USD cost tracker", ec=ACCENT_BLUE)

    # Vertical connections inside Serve Container
    _arrow(ax, 0.142, 0.655, 0.142, 0.542, MUTED)
    _arrow(ax, 0.357, 0.655, 0.357, 0.542, MUTED)
    _arrow(ax, 0.572, 0.655, 0.572, 0.542, MUTED)
    _arrow(ax, 0.195, 0.385, 0.195, 0.332, MUTED)
    _arrow(ax, 0.518, 0.385, 0.518, 0.332, MUTED)

    # Right column: External boundaries (ordered to match non-crossing connections)
    _draw_box(ax, 0.745, 0.59, 0.225, 0.20, "Task Container", "No internet access\nProject CAD/PDF/XLSX\nLocal MCP app servers\n(exec/read/write/http)", fc="#0F2A2A", ec=ACCENT_TEAL, lw=1.8)
    _draw_box(ax, 0.745, 0.17, 0.225, 0.20, "Egress Proxy -> Model API", "12 Google-sponsored models\nMODEL_BASE_URL / API_KEY\nFixed Pareto token pricing\n(no web search / hosted tools)", fc="#1E1B4B", ec=ACCENT_VIOLET, lw=1.8)

    # Non-crossing external arrows:
    # 1) HTTPS SSE straight across from ResilientModelClient -> Egress Proxy
    _arrow(ax, 0.665, 0.25, 0.740, 0.25, ACCENT_VIOLET, lw=2.0)
    ax.text(0.715, 0.305, "HTTPS SSE", color=ACCENT_VIOLET, ha="center", va="center", fontsize=6.6, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.18", facecolor=BG, edgecolor=ACCENT_VIOLET, lw=0.8), zorder=5)

    # 2) WS v1 routed cleanly through bottom corridor below Serve boxes -> up right gap -> Task Container
    ws_path_x = [0.195, 0.195, 0.715, 0.715, 0.740]
    ws_path_y = [0.172, 0.152, 0.152, 0.690, 0.690]
    ax.plot(ws_path_x[:-1], ws_path_y[:-1], color=ACCENT_TEAL, lw=1.9)
    _arrow(ax, ws_path_x[-2], ws_path_y[-2], ws_path_x[-1], ws_path_y[-1], ACCENT_TEAL, lw=1.9)
    ax.text(0.715, 0.485, "WS v1", color=ACCENT_TEAL, ha="center", va="center", fontsize=8.0, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.22", facecolor=BG, edgecolor=ACCENT_TEAL, lw=0.9))

    # Footer bar
    ax.text(
        0.5,
        0.065,
        "Fair-Play Compliant: Zero hard-coded task IDs | Zero grader/artifact reads | All calculations executed in Python inside the task container\n"
        "Default target model: google-cloud/gemini-4-hydrogen ($1.50 in / $7.50 out / $0.075 cached per 1M, xhigh) | Switchable across all 12 models via configs/",
        color=MUTED,
        ha="center",
        va="center",
        fontsize=8.3,
        linespacing=1.45,
    )

    fig.tight_layout(pad=0.3)
    fig.savefig(OUT_DIR / "fig1_architecture.png", dpi=180, facecolor=BG)
    plt.close(fig)


def make_model_pricing_chart() -> None:
    models = sorted(
        GOOGLE_CLOUD_MODELS.values(),
        key=lambda m: (m.input_per_1m + m.output_per_1m),
    )
    labels = [m.display_name for m in models]
    in_rates = [m.input_per_1m for m in models]
    out_rates = [m.output_per_1m for m in models]
    cache_rates = [m.cached_input_per_1m if m.cached_input_per_1m is not None else 0.0 for m in models]

    # Illustrative unit-workload cost: 2.0M prompt (60% cached), 150K output per task
    unit_costs = []
    for m in models:
        c_rate = m.cached_input_per_1m if m.cached_input_per_1m is not None else m.input_per_1m
        task_cost = (0.8 * m.input_per_1m + 1.2 * c_rate + 0.15 * m.output_per_1m)
        unit_costs.append(task_cost)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.8), dpi=180)
    fig.patch.set_facecolor(BG)
    for ax in (ax1, ax2):
        ax.set_facecolor(PANEL)
        ax.tick_params(colors=TEXT, labelsize=8.6)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        for spine in ("left", "bottom"):
            ax.spines[spine].set_color("#475569")

    y = np.arange(len(labels))
    h = 0.36
    ax1.barh(y - h / 2, in_rates, height=h, color=ACCENT_BLUE, label="Input ($/1M)")
    ax1.barh(y + h / 2, out_rates, height=h, color=ACCENT_CORAL, label="Output ($/1M)")
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels, color=TEXT, fontsize=8.8)
    ax1.set_xlabel("USD per 1M Tokens (Fixed Competition Rates)", color=MUTED, fontsize=9.5)
    ax1.set_title("Token Pricing: All 12 Google-Sponsored Models", color=TEXT, fontsize=11.5, fontweight="bold", pad=10)
    ax1.legend(loc="lower right", facecolor=BG, edgecolor="#475569", labelcolor=TEXT, fontsize=8.5)
    ax1.grid(axis="x", color="#334155", alpha=0.6, linestyle="--")

    colors = [
        ACCENT_AMBER if m.model_id == "gemini-4-hydrogen" else (ACCENT_TEAL if m.family == "gemini" else ACCENT_VIOLET)
        for m in models
    ]
    bars = ax2.barh(y, unit_costs, height=0.62, color=colors)
    ax2.set_yticks(y)
    ax2.set_yticklabels([""] * len(labels))
    ax2.set_xlabel("Illustrative Cost / Task ($ USD) — 2M in (60% cached), 150K out", color=MUTED, fontsize=9.2)
    ax2.set_title("Normalized Workload Cost (Not Measured Scores)", color=TEXT, fontsize=11.5, fontweight="bold", pad=10)
    ax2.grid(axis="x", color="#334155", alpha=0.6, linestyle="--")
    for bar, val, m in zip(bars, unit_costs, models):
        suffix = "  <- default target" if m.model_id == "gemini-4-hydrogen" else ("  *new Dec 22" if m.model_id == "gemini-helium" else "")
        ax2.text(val + 0.12, bar.get_y() + bar.get_height() / 2, f"${val:.2f}{suffix}", color=TEXT, va="center", fontsize=8.0, fontweight="bold" if suffix else "normal")
    ax2.set_xlim(0, max(unit_costs) * 1.38)

    fig.suptitle(
        "Figure 2: Official Fixed-Rate Model Pricing Landscape (Live Score-vs-Cost Overlay Pending Docker/HF Dev Run)",
        color=TEXT,
        fontsize=12.8,
        fontweight="bold",
        y=0.98,
    )
    fig.text(
        0.5,
        0.015,
        "Source: Official Kaggle 'Model Pricing Clarification' + google-research/ple commit 40357c967e (Helium rate per published API tier; confirm pinned Kaggle thread).",
        color=MUTED,
        ha="center",
        fontsize=8.2,
    )
    fig.tight_layout(rect=[0, 0.035, 1, 0.94])
    fig.savefig(OUT_DIR / "fig2_model_pricing_pareto_space.png", dpi=180, facecolor=BG)
    plt.close(fig)


def make_benchmark_breakdown_chart() -> None:
    if OFFICIAL_DEV_SET is not None and OFFICIAL_DEV_SET.exists():
        dev = yaml.safe_load(OFFICIAL_DEV_SET.read_text(encoding="utf-8"))
        tasks = dev["tasks"]
    else:
        tasks = []

    domain_order = ["Structural engineering", "Civil engineering", "Electrical engineering", "Mechanical engineering"]
    short_names = ["Structural", "Civil", "Electrical", "Mechanical"]
    dev_counts = [sum(1 for t in tasks if t["domain"] == d) for d in domain_order]
    # Official hidden test split verified from Kaggle Overview page: 6 Structural, 9 Civil, 18 Electrical, 23 Mechanical
    hidden_counts = [6, 9, 18, 23]

    grader_types = ["checks", "checks-judge", "rubric"]
    grader_matrix = {
        g: [sum(1 for t in tasks if t["domain"] == d and t["grading"] == g) for d in domain_order]
        for g in grader_types
    }

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.4), dpi=180)
    fig.patch.set_facecolor(BG)
    for ax in (ax1, ax2):
        ax.set_facecolor(PANEL)
        ax.tick_params(colors=TEXT, labelsize=9.2)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        for spine in ("left", "bottom"):
            ax.spines[spine].set_color("#475569")

    x = np.arange(len(short_names))
    w = 0.36
    b1 = ax1.bar(x - w / 2, dev_counts, width=w, color=ACCENT_BLUE, label=f"Public Dev ({sum(dev_counts)})")
    b2 = ax1.bar(x + w / 2, hidden_counts, width=w, color=ACCENT_TEAL, label=f"Hidden Test ({sum(hidden_counts)})")
    ax1.set_xticks(x)
    ax1.set_xticklabels(short_names, color=TEXT)
    ax1.set_ylabel("Number of Tasks", color=MUTED, fontsize=9.8)
    ax1.set_title("85-Task Split Across Engineering Disciplines", color=TEXT, fontsize=11.5, fontweight="bold", pad=10)
    ax1.legend(facecolor=BG, edgecolor="#475569", labelcolor=TEXT, fontsize=8.8)
    ax1.grid(axis="y", color="#334155", alpha=0.6, linestyle="--")
    for bars in (b1, b2):
        for bar in bars:
            val = int(bar.get_height())
            ax1.text(bar.get_x() + bar.get_width() / 2, val + 0.35, str(val), color=TEXT, ha="center", va="bottom", fontsize=8.5, fontweight="bold")

    bottom = np.zeros(len(short_names))
    g_colors = {"checks": ACCENT_GREEN, "checks-judge": ACCENT_AMBER, "rubric": ACCENT_VIOLET}
    for g in grader_types:
        vals = np.array(grader_matrix[g])
        ax2.bar(x, vals, width=0.56, bottom=bottom, color=g_colors[g], label=f"{g} ({int(vals.sum())})")
        bottom += vals
    ax2.set_xticks(x)
    ax2.set_xticklabels(short_names, color=TEXT)
    ax2.set_ylabel("Public Dev Tasks", color=MUTED, fontsize=9.8)
    ax2.set_title("Public Dev Grading Method Mix (29 Tasks)", color=TEXT, fontsize=11.5, fontweight="bold", pad=10)
    ax2.legend(facecolor=BG, edgecolor="#475569", labelcolor=TEXT, fontsize=8.8)
    ax2.grid(axis="y", color="#334155", alpha=0.6, linestyle="--")
    for idx, total in enumerate(bottom):
        ax2.text(idx, total + 0.25, str(int(total)), color=TEXT, ha="center", va="bottom", fontsize=8.8, fontweight="bold")

    fig.suptitle(
        "Figure 3: Official PLE Benchmark Composition by Discipline & Grader (Failure Counts Pending Live Dev Run)",
        color=TEXT,
        fontsize=12.6,
        fontweight="bold",
        y=0.98,
    )
    fig.text(
        0.5,
        0.015,
        "Source: google-research/ple eval/dev_set.yaml & Kaggle Competition Overview. Update with real per-task failure breakdown after eval/run.py.",
        color=MUTED,
        ha="center",
        fontsize=8.2,
    )
    fig.tight_layout(rect=[0, 0.035, 1, 0.94])
    fig.savefig(OUT_DIR / "fig3_dev_set_domain_breakdown.png", dpi=180, facecolor=BG)
    plt.close(fig)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    make_cover_banner()
    make_architecture_diagram()
    make_model_pricing_chart()
    make_benchmark_breakdown_chart()
    print(f"Generated 4 figures in {OUT_DIR}")


if __name__ == "__main__":
    main()
