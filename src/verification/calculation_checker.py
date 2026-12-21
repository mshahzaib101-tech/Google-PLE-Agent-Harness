"""Dimensional, unit, and numeric sanity checks for engineering calculations."""

from __future__ import annotations

import math
from typing import Optional

UNIT_FAMILY_CONVERSIONS: dict[str, tuple[str, float]] = {
    # Length -> meters
    "m": ("length", 1.0),
    "mm": ("length", 0.001),
    "cm": ("length", 0.01),
    "ft": ("length", 0.3048),
    "in": ("length", 0.0254),
    # Force -> Newtons
    "n": ("force", 1.0),
    "kn": ("force", 1000.0),
    "lb": ("force", 4.448221615),
    "lbf": ("force", 4.448221615),
    "kip": ("force", 4448.221615),
    "kips": ("force", 4448.221615),
    # Pressure/stress -> Pa
    "pa": ("pressure", 1.0),
    "kpa": ("pressure", 1000.0),
    "mpa": ("pressure", 1_000_000.0),
    "psi": ("pressure", 6894.757293),
    "ksi": ("pressure", 6_894_757.293),
    "psf": ("pressure", 47.88025898),
    # Line load -> N/m
    "n/m": ("line_load", 1.0),
    "kn/m": ("line_load", 1000.0),
    "plf": ("line_load", 14.59390294),
    "klf": ("line_load", 14_593.90294),
}


def convert_unit(value: float, from_unit: str, to_unit: str) -> float:
    """Converts between compatible engineering units with strict family checking."""
    fu = from_unit.strip().lower()
    tu = to_unit.strip().lower()
    if fu not in UNIT_FAMILY_CONVERSIONS:
        raise ValueError(f"Unknown source unit: {from_unit!r}")
    if tu not in UNIT_FAMILY_CONVERSIONS:
        raise ValueError(f"Unknown target unit: {to_unit!r}")
    fam_from, factor_from = UNIT_FAMILY_CONVERSIONS[fu]
    fam_to, factor_to = UNIT_FAMILY_CONVERSIONS[tu]
    if fam_from != fam_to:
        raise ValueError(f"Incompatible unit dimensions: {from_unit!r} ({fam_from}) vs {to_unit!r} ({fam_to})")
    return (value * factor_from) / factor_to


def check_unit_sanity(value: float, unit: str) -> dict:
    """Basic finiteness and recognized-unit check."""
    ok = math.isfinite(value) and unit.strip().lower() in UNIT_FAMILY_CONVERSIONS
    return {"ok": ok, "value": value, "unit": unit, "finite": math.isfinite(value)}


def check_numeric_bounds(
    value: float,
    low: Optional[float] = None,
    high: Optional[float] = None,
    name: str = "value",
) -> dict:
    """Checks whether a computed quantity is finite and within physical bounds."""
    if not math.isfinite(value):
        return {"ok": False, "reason": f"{name} is not finite ({value})"}
    if low is not None and value < low:
        return {"ok": False, "reason": f"{name}={value} is below minimum bound {low}"}
    if high is not None and value > high:
        return {"ok": False, "reason": f"{name}={value} exceeds maximum bound {high}"}
    return {"ok": True, "reason": f"{name}={value} within bounds"}
