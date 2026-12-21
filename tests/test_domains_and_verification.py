"""Tests for all four engineering domains, artifact validation, hard-gates, and PLE scoring."""

from __future__ import annotations

import math
import pathlib
import sys
import zipfile

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.evaluation.metrics import (
    QUALIFICATION_THRESHOLD,
    RunPoint,
    constrained_item_score,
    pareto_frontier,
    task_run_mean,
)
from src.tools.domains import build_domain_guidance, detect_domains
from src.tools.domains.civil import (
    broad_crested_weir_flow_cfs,
    compaction_acceptance_check,
    factor_of_safety,
    reconcile_estimate_rows,
)
from src.tools.domains.electrical import derated_ampacity, voltage_drop_check, voltage_drop_volts
from src.tools.domains.mechanical import les_mesh_quality_ratio, npv_cash_flows, pipe_velocity_fps, water_flow_gpm
from src.tools.domains.structural import (
    check_load_equilibrium,
    demand_capacity_ratio,
    diaphragm_chord_force,
    diaphragm_unit_shear,
)
from src.tools.ledger import EngineeringLedger
from src.verification.artifact_validator import validate_local_file
from src.verification.calculation_checker import check_numeric_bounds, convert_unit
from src.verification.gate_evaluator import evaluate_ledger_gates


def test_domain_detection_all_four_disciplines() -> None:
    assert "structural" in detect_domains("Calculate seismic diaphragm shear and steel roof deck gage per ASCE 7.")
    assert "civil" in detect_domains("Verify spread footing settlement on clay from geotechnical boring logs.")
    assert "electrical" in detect_domains("Size low-voltage feeder cable for voltage drop and duct-bank ampacity per NEC.")
    assert "mechanical" in detect_domains("Route clash-free chilled water piping and cable tray in an IFC4 MEP model.")
    guidance = build_domain_guidance(["structural", "mechanical"])
    assert "Structural Engineering Checks" in guidance
    assert "PE/SE" in guidance


def test_structural_helpers() -> None:
    eq = check_load_equilibrium([120.0, 80.0], [100.0, 100.0])
    assert eq["balanced"] is True
    assert not check_load_equilibrium([120.0], [100.0])["balanced"]
    assert math.isclose(diaphragm_chord_force(600.0, 60.0), 10.0)
    assert math.isclose(diaphragm_unit_shear(30.0, 60.0, "plf"), 500.0)
    assert demand_capacity_ratio(0.85, 1.0)["passes"] is True
    assert demand_capacity_ratio(1.05, 1.0)["passes"] is False


def test_civil_helpers() -> None:
    q = broad_crested_weir_flow_cfs(width_ft=20.0, head_ft=1.0)
    assert math.isclose(q, 61.8, rel_tol=1e-4)
    assert factor_of_safety(3.0, 1.5, required_fs=2.0)["passes"] is True
    comp = compaction_acceptance_check([96.2, 95.5, 93.8], min_pct_proctor=95.0)
    assert comp["passes"] is False and comp["fail_count"] == 1
    rec = reconcile_estimate_rows([(10, 25.0, 250.0), (5, 100.0, 490.0)])
    assert rec["ok"] is False and len(rec["mismatches"]) == 1


def test_electrical_helpers() -> None:
    vd = voltage_drop_volts(current_a=200.0, length_ft=250.0, r_ohm_per_kft=0.062, x_ohm_per_kft=0.044, power_factor=0.85)
    chk = voltage_drop_check(vd, nominal_voltage=480.0, max_pct=3.0)
    assert chk["v_drop_v"] > 0 and chk["passes"] is True
    assert math.isclose(derated_ampacity(310.0, 0.88, 0.80), 218.24, rel_tol=1e-4)


def test_mechanical_helpers() -> None:
    gpm = water_flow_gpm(heat_btuh=1_000_000.0, delta_t_f=10.0)
    assert math.isclose(gpm, 200.0)
    vel = pipe_velocity_fps(flow_gpm=200.0, inner_diameter_in=4.026)
    assert 4.0 < vel < 6.0
    npv = npv_cash_flows([-100.0, 60.0, 60.0], discount_rate=0.10)
    assert round(npv, 2) == 4.13
    assert les_mesh_quality_ratio(1.6, 0.1)["band"] == "fine"
    assert les_mesh_quality_ratio(0.2, 0.1)["meets_coarse_min"] is False


def test_unit_conversion_and_bounds() -> None:
    assert math.isclose(convert_unit(1.0, "klf", "plf"), 1000.0, rel_tol=1e-5)
    assert math.isclose(convert_unit(10.0, "ft", "m"), 3.048, rel_tol=1e-6)
    with pytest.raises(ValueError, match="Incompatible unit"):
        convert_unit(1.0, "ft", "psi")
    assert check_numeric_bounds(5.0, low=0.0, high=10.0)["ok"] is True
    assert check_numeric_bounds(float("nan"))["ok"] is False


def test_artifact_validator_formats(tmp_path: pathlib.Path) -> None:
    good_py = tmp_path / "solution.py"
    good_py.write_text("x = 1 + 2\n", encoding="utf-8")
    assert validate_local_file(good_py) == []

    bad_py = tmp_path / "broken.py"
    bad_py.write_text("def oops(:\n", encoding="utf-8")
    assert validate_local_file(bad_py)[0].severity == "error"

    good_ifc = tmp_path / "model.ifc"
    good_ifc.write_text("ISO-10303-21;\nHEADER;\nENDSEC;\nDATA;\nENDSEC;\nEND-ISO-10303-21;\n", encoding="utf-8")
    assert validate_local_file(good_ifc) == []

    bad_pdf = tmp_path / "memo.pdf"
    bad_pdf.write_text("not a pdf", encoding="utf-8")
    assert validate_local_file(bad_pdf)[0].severity == "error"

    good_zip = tmp_path / "submission.zip"
    with zipfile.ZipFile(good_zip, "w") as zf:
        zf.writestr("report.md", "ok")
    assert validate_local_file(good_zip) == []


def test_ple_scoring_and_pareto_frontier() -> None:
    # Hard gate failure caps score at 0.4 even if O == 1.0
    assert math.isclose(constrained_item_score(1.0, False, 1.0, 0.0), 0.4)
    # All constraints met + optimal objective -> 1.0
    assert math.isclose(constrained_item_score(1.0, True, 1.0, 0.5), 1.0)
    # All constraints met + naive baseline -> 0.4
    assert math.isclose(constrained_item_score(1.0, True, 0.5, 0.5), 0.4)
    assert math.isclose(task_run_mean([0.5, 0.5], total_tasks=4), 0.25)

    pts = [
        RunPoint("cheap-low", "google-cloud/gpt-oss-120b", 0.12, 0.5),   # below 0.138 gate
        RunPoint("hydrogen", "google-cloud/gemini-4-hydrogen", 0.45, 5.0),
        RunPoint("dominated", "google-cloud/gemini-4-argon", 0.42, 12.0),
        RunPoint("frontier-hi", "google-cloud/claude-opus-5-5", 0.52, 15.0),
    ]
    front = pareto_frontier(pts, min_score=QUALIFICATION_THRESHOLD)
    names = [p.name for p in front]
    assert "frontier-hi" in names and "hydrogen" in names
    assert "cheap-low" not in names and "dominated" not in names


def test_hard_gate_ledger_evaluation() -> None:
    ledger = EngineeringLedger()
    ledger.upsert_deliverable("/app/out.ifc", "ifc", status="verified")
    ledger.upsert_constraint("C1", "Zero clashes", hard=True, status="pass")
    assert evaluate_ledger_gates(ledger).all_hard_gates_pass is True
    assert evaluate_ledger_gates(ledger).to_prompt_feedback() == "PASS"

    ledger.upsert_constraint("C2", "Seismic drift <= limit", hard=True, status="fail")
    rep = evaluate_ledger_gates(ledger)
    assert rep.all_hard_gates_pass is False
    assert rep.score_cap == 0.4
    assert "C2" in rep.to_prompt_feedback()
