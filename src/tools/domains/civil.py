"""Civil engineering domain guidance, checks, and textbook helpers."""

from __future__ import annotations

import math

CIVIL_KEYWORDS: tuple[str, ...] = (
    "footing",
    "spread footing",
    "aggregate pier",
    "settlement",
    "bearing capacity",
    "geotechnical",
    "boring",
    "groundwater",
    "shoring",
    "excavation",
    "compaction",
    "proctor",
    "earthwork",
    "spillway",
    "stormwater",
    "grading",
    "drainage",
    "setback",
    "landscape",
    "ifc",
    "bond",
    "engineer's estimate",
    "constructability",
    "civil",
)

CIVIL_GUIDANCE = """### Civil & Geotechnical Engineering Checks
- Anchor every soil parameter (unit weight, cohesion, friction angle, Cc, Cr, OCR, allowable bearing, groundwater elevation) to a cited boring log, lab sheet, or geotech report section—never invent subsurface values.
- Separate immediate/elastic settlement from primary consolidation settlement (and check normally consolidated vs overconsolidated stress paths relative to preconsolidation pressure σ'_p).
- Check hydrostatic/buoyancy effects and temporary shoring stability when groundwater is logged above excavation or footing depth.
- For grading, stormwater, and emergency spillway checks, verify invert elevations, freeboard, weir head, discharge capacity, and datum consistency (NAVD88 vs local datum).
- For site-layout IFC models, validate spatial clearances, zoning setbacks, phase boundaries, and valid IFC schema/EOF integrity programmatically via script.
- For cost estimates and compaction acceptance logs, reconcile every line-item extension (`qty * unit_price`), subtotal, contingency, and pass/fail test ratio against the specification threshold."""


def broad_crested_weir_flow_cfs(width_ft: float, head_ft: float, coeff: float = 3.09) -> float:
    """US-customary weir equation Q = C * L * H^(3/2) in cfs (default C=3.09 broad-crested)."""
    if width_ft <= 0 or head_ft < 0 or coeff <= 0:
        raise ValueError("Weir width/coeff must be positive and head non-negative.")
    return coeff * width_ft * (head_ft ** 1.5)


def factor_of_safety(resisting: float, driving: float, required_fs: float = 1.5) -> dict:
    """Computes Factor of Safety = resisting / driving against a required threshold."""
    if driving <= 0:
        return {"fs": math.inf, "required_fs": required_fs, "passes": True}
    fs = resisting / driving
    return {"fs": fs, "required_fs": required_fs, "passes": fs >= required_fs}


def compaction_acceptance_check(
    measured_pct: list[float],
    min_pct_proctor: float = 95.0,
) -> dict:
    """Audits field density tests against minimum relative compaction specification."""
    if not measured_pct:
        return {"count": 0, "passes": False, "failures": [], "min_measured": None}
    failures = [v for v in measured_pct if v < min_pct_proctor]
    return {
        "count": len(measured_pct),
        "threshold_pct": min_pct_proctor,
        "min_measured": min(measured_pct),
        "mean_measured": sum(measured_pct) / len(measured_pct),
        "fail_count": len(failures),
        "failures": failures,
        "passes": len(failures) == 0,
    }


def reconcile_estimate_rows(rows: list[tuple[float, float, float]], tol: float = 0.01) -> dict:
    """Verifies `(qty, unit_price, stated_total)` line items and overall sum."""
    mismatches = []
    computed_grand = 0.0
    stated_grand = 0.0
    for idx, (qty, price, stated) in enumerate(rows):
        expected = qty * price
        computed_grand += expected
        stated_grand += stated
        if abs(expected - stated) > tol:
            mismatches.append(
                {"row": idx, "expected": round(expected, 4), "stated": stated, "diff": round(expected - stated, 4)}
            )
    return {
        "ok": len(mismatches) == 0,
        "mismatches": mismatches,
        "computed_total": round(computed_grand, 2),
        "stated_total": round(stated_grand, 2),
        "grand_diff": round(computed_grand - stated_grand, 2),
    }
