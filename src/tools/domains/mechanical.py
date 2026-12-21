"""Mechanical engineering domain guidance, checks, and textbook helpers."""

from __future__ import annotations

import math

MECHANICAL_KEYWORDS: tuple[str, ...] = (
    "mep",
    "routing",
    "clash",
    "cable tray",
    "busway",
    "chilled water",
    "condenser water",
    "cooling tower",
    "heat rejection",
    "life-cycle cost",
    "life cycle cost",
    "lcc",
    "hvac",
    "flushing",
    "passivation",
    "pcw",
    "fire",
    "furnace",
    "les",
    "mesh",
    "convergence",
    "sprinkler",
    "ifc4",
    "piping",
    "mechanical",
)

MECHANICAL_GUIDANCE = """### Mechanical, MEP & Fire Engineering Checks
- For 3D MEP routing tasks, parse ALL reference drawings/elevations/structural offsets before routing; programmatically verify zero clashes (bounding-box / geometry intersection tests), minimum clearances, sprinkler coverage zones, and valid IFC4 export schema.
- For hydronic/cooling loops, verify flow balance (`Q_gpm = heat_btuh / (500 * delta_T_F)`), pipe velocity bounds, pressure-drop calculations, pump head/NPSH, and equipment redundancy.
- For life-cycle cost (LCC) analyses, compute NPV / present value explicitly in Python using the stated real or nominal discount rate, study period, escalation rates, capital, energy, water, O&M, replacement, and residual value—never mix real and nominal rates!
- For flushing/passivation MOPs, verify flush velocity/Reynolds number, chemistry targets, dead-leg isolation, filtration steps, waste neutralization, acceptance criteria, and hold points.
- For fire-resistance simulation validation and LES mesh-resolution audits, quantify error metrics (RMSE, bias, peak delta), check characteristic fire diameter ratio `D*/dx`, Courant/CFL & residual convergence trends, and clearly state whether the simulation is acceptable for its intended engineering decision."""


def water_flow_gpm(heat_btuh: float, delta_t_f: float) -> float:
    """Standard hydronic water relation: GPM = BTU/h / (500 * deltaT_F)."""
    if delta_t_f <= 0:
        raise ValueError("delta_t_f must be positive.")
    return heat_btuh / (500.0 * delta_t_f)


def npv_cash_flows(cash_flows: list[float], discount_rate: float) -> float:
    """Net Present Value for annual end-of-period cash flows starting at year 0."""
    if discount_rate <= -1.0:
        raise ValueError("discount_rate must be > -1.0.")
    return sum(cf / ((1.0 + discount_rate) ** t) for t, cf in enumerate(cash_flows))


def les_mesh_quality_ratio(d_star_m: float, cell_size_m: float) -> dict:
    """Characteristic fire diameter ratio D*/dx (common LES guidance: ~4–16)."""
    if d_star_m <= 0 or cell_size_m <= 0:
        raise ValueError("d_star_m and cell_size_m must be positive.")
    ratio = d_star_m / cell_size_m
    if ratio >= 16:
        band = "fine"
    elif ratio >= 10:
        band = "moderate"
    elif ratio >= 4:
        band = "coarse"
    else:
        band = "under-resolved"
    return {"d_star_over_dx": ratio, "band": band, "meets_coarse_min": ratio >= 4.0}


def pipe_velocity_fps(flow_gpm: float, inner_diameter_in: float) -> float:
    """Water velocity in ft/s from volumetric flow (GPM) and inner diameter (in)."""
    if inner_diameter_in <= 0:
        raise ValueError("inner_diameter_in must be positive.")
    # Q (ft^3/s) = flow_gpm / 448.831; A (ft^2) = pi * (d/12)^2 / 4
    q_cfs = flow_gpm / 448.8311688
    area_sqft = math.pi * ((inner_diameter_in / 12.0) ** 2) / 4.0
    return q_cfs / area_sqft
