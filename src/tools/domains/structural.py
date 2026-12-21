"""Structural engineering domain guidance, checks, and textbook helpers."""

from __future__ import annotations

import math

STRUCTURAL_KEYWORDS: tuple[str, ...] = (
    "seismic",
    "diaphragm",
    "shear wall",
    "shear-wall",
    "roof deck",
    "wind load",
    "lateral load",
    "collector",
    "chord",
    "steel frame",
    "moment frame",
    "fastener",
    "gage",
    "lrfd",
    "asd",
    "asce 7",
    "aisc",
    "engineer of record",
    "eor",
    "structural",
    "gravity load",
)

STRUCTURAL_GUIDANCE = """### Structural Engineering Checks
- Explicitly state governing codes/editions cited in project files (e.g., ASCE 7, AISC 360, AISI S100/S310, ACI 318, IBC) and whether LRFD or ASD load combinations govern.
- Verify load-path equilibrium numerically in Python: sum of applied lateral forces MUST equal sum of shear-wall reactions (`sum(V_applied) == sum(R_walls)` within tolerance).
- Double-check units at every transfer (psf -> plf -> kips, kips/ft vs lb/ft, ft vs in, ksi vs psi).
- Confirm controlling limit states (strength, shear buckling, chord tension/compression, collector transfer, uplift, deflection/drift) with demand-to-capacity ratios (DCR <= 1.0).
- When revising drawings or responding to Engineer-of-Record markups, cross-check sheet indexes, revision clouds, callouts, and comment dispositions for 100% traceability."""


def check_load_equilibrium(applied_forces: list[float], reactions: list[float], rel_tol: float = 0.01) -> dict:
    """Checks global force equilibrium between applied loads and support reactions."""
    total_applied = sum(applied_forces)
    total_reaction = sum(reactions)
    diff = abs(total_applied - total_reaction)
    denom = max(abs(total_applied), 1e-9)
    rel_err = diff / denom
    return {
        "balanced": rel_err <= rel_tol,
        "total_applied": total_applied,
        "total_reaction": total_reaction,
        "abs_error": diff,
        "rel_error": rel_err,
    }


def diaphragm_chord_force(moment_kip_ft: float, depth_ft: float) -> float:
    """Textbook diaphragm chord tension/compression force: T = C = M / d (kips)."""
    if depth_ft <= 0:
        raise ValueError("Diaphragm depth must be positive.")
    return moment_kip_ft / depth_ft


def diaphragm_unit_shear(shear_kips: float, depth_ft: float, units: str = "plf") -> float:
    """Unit shear v = V / d in `plf` (default) or `klf`."""
    if depth_ft <= 0:
        raise ValueError("Diaphragm depth must be positive.")
    klf = shear_kips / depth_ft
    if units == "klf":
        return klf
    if units == "plf":
        return klf * 1000.0
    raise ValueError(f"Unsupported unit {units!r}; use 'plf' or 'klf'.")


def demand_capacity_ratio(demand: float, capacity: float) -> dict:
    """Computes DCR = demand / capacity and flags hard-constraint safety compliance."""
    if capacity <= 0 or math.isnan(capacity):
        raise ValueError("Capacity must be a positive finite number.")
    dcr = demand / capacity
    return {"dcr": dcr, "passes": dcr <= 1.0, "margin_pct": (1.0 - dcr) * 100.0}
