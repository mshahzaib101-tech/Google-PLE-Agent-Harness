"""Electrical engineering domain guidance, checks, and textbook helpers."""

from __future__ import annotations

import math

ELECTRICAL_KEYWORDS: tuple[str, ...] = (
    "voltage drop",
    "ampacity",
    "duct bank",
    "duct-bank",
    "cable sizing",
    "wire schedule",
    "feeder",
    "switchboard",
    "interconnection",
    "backfeed",
    "permission to operate",
    "pto",
    "solar",
    "pv",
    "13.8 kv",
    "medium-voltage",
    "conveyance",
    "division 26",
    "witness test",
    "bill of materials",
    "device takeoff",
    "nec",
    "electrical",
)

ELECTRICAL_GUIDANCE = """### Electrical Engineering Checks
- Explicitly check NEC/IEEE/utility tariff rules cited in project documents (ampacity correction for ambient temperature, conduit fill/grouping, thermal resistivity rho, duct-bank geometry).
- Verify voltage-drop formulas by system phase (`3-phase: sqrt(3)*I*(R*cos(theta)+X*sin(theta))*L/1000`; `1-phase: 2*I*(R*cos(theta)+X*sin(theta))*L/1000`) and check branch vs feeder vs total drop limits (commonly 3% / 5% unless task specifies otherwise).
- Check equipment grounding conductor (EGC), short-circuit/withstand ratings, breaker frame/trip coordination, and derating factors before finalizing cable sizes.
- For solar/PV interconnection, supplemental review, backfeed, or PTO memos, verify every checklist prerequisite (witness test, protective relay settings, easement/agreement status, utility queue study) and state exact go/no-go blockers with dates.
- For BOM/device takeoffs and conveyance studies, verify count conservation from drawing sheets, unit prices, extensions, phase/conductor lengths, and spec-section cross-references (Division 26)."""


def voltage_drop_volts(
    current_a: float,
    length_ft: float,
    r_ohm_per_kft: float,
    x_ohm_per_kft: float = 0.0,
    power_factor: float = 0.85,
    three_phase: bool = True,
) -> float:
    """Computes AC voltage drop (V) using exact impedance projection."""
    if not (0.0 < power_factor <= 1.0):
        raise ValueError("power_factor must be in (0, 1].")
    if current_a < 0 or length_ft < 0:
        raise ValueError("current_a and length_ft must be non-negative.")
    sin_phi = math.sqrt(max(0.0, 1.0 - power_factor ** 2))
    mult = math.sqrt(3.0) if three_phase else 2.0
    z_eff = r_ohm_per_kft * power_factor + x_ohm_per_kft * sin_phi
    return mult * current_a * z_eff * (length_ft / 1000.0)


def voltage_drop_check(
    v_drop: float,
    nominal_voltage: float,
    max_pct: float = 3.0,
) -> dict:
    """Evaluates percent voltage drop against the allowable hard limit."""
    if nominal_voltage <= 0:
        raise ValueError("nominal_voltage must be positive.")
    pct = (v_drop / nominal_voltage) * 100.0
    return {"v_drop_v": v_drop, "v_drop_pct": pct, "max_pct": max_pct, "passes": pct <= max_pct}


def derated_ampacity(
    base_ampacity_a: float,
    temp_factor: float = 1.0,
    grouping_factor: float = 1.0,
    other_factor: float = 1.0,
) -> float:
    """Applies multiplicative NEC-style ampacity derating factors."""
    for name, f in (("temp", temp_factor), ("grouping", grouping_factor), ("other", other_factor)):
        if f <= 0:
            raise ValueError(f"{name}_factor must be positive.")
    return base_ampacity_a * temp_factor * grouping_factor * other_factor
