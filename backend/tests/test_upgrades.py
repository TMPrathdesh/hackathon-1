"""Tests for the upgraded rules, sizing optimiser, DISCOM analytics fixes and synthetic data pipeline."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.config_loader import load_assumptions_config, load_tariff_config
from app.services.discom_analytics import get_discom_overview
from app.services.solar_calculator import (
    monthly_consumption_curve,
    run_rooftop_solar_calculation,
    settlement_months,
)
from app.services.tariff_engine import simulate_annual_net_metering_bills
from ml.features import align_to_known_category, standardize_canonical_frame
from ml.score_submission import score
from ml.submit import generate_s5_submission
from ml.train import run_training_pipeline
from scripts.generate_synthetic_dataset import MANIFEST_NAME, write_dataset

client = TestClient(app)


def test_settlement_period_runs_april_to_march() -> None:
    months = settlement_months(4, today=date(2026, 12, 11))
    assert [m.label for m in (months[0], months[-1])] == ["2026-04", "2027-03"]
    assert [m.short for m in months[:2]] == ["Apr", "May"]
    early = settlement_months(4, today=date(2027, 2, 1))
    assert early[0].label == "2026-04"


def test_seasonal_consumption_preserves_average() -> None:
    assumptions = load_assumptions_config()
    curve = monthly_consumption_curve(300.0, "domestic", settlement_months(4), assumptions)
    assert len(curve) == 12
    assert abs(np.mean(curve) - 300.0) < 1e-6
    assert max(curve) > 1.1 * min(curve)  # summer peak is visible


def test_year_end_surplus_compensation_when_configured() -> None:
    cfg = load_tariff_config()
    rules = cfg.net_metering_rules.model_copy(update={"year_end_surplus_compensation_inr_per_kwh": 3.0})
    sim = simulate_annual_net_metering_bills(
        monthly_gross_consumption_kwh=[100.0] * 12,
        monthly_import_kwh=[50.0] * 12,
        monthly_export_kwh=[60.0] * 12,
        sanctioned_load_kw=2.0,
        tariff_plan=cfg.tariffs["domestic_lt"],
        net_metering_rules=rules,
    )
    assert sim["year_end_surplus_kwh"] == 120.0
    assert sim["year_end_surplus_compensation_inr"] == 360.0
    assert sim["year_end_lapsed_credit_kwh"] == 0.0


def test_recommendation_respects_90pct_cap_and_maximises_npv() -> None:
    res = run_rooftop_solar_calculation(
        location="Bhubaneswar",
        consumer_category="Domestic",
        sanctioned_load_kw=5.0,
        phase="1-Phase",
        proposed_capacity_kw=3.0,
        monthly_consumption_kwh=300.0,
    )
    rec = res["recommendation"]["capacity_kw"]
    options = res["sizing_options"]
    compliant = [o for o in options if o["generation_to_consumption_pct"] <= 90.5]
    assert any(o["capacity_kw"] == rec for o in compliant)
    assert rec == max(compliant, key=lambda o: o["npv_inr"])["capacity_kw"]
    assert res["inputs_resolved"]["settlement_period"].startswith("FY ")
    assert res["headline"]["net_investment_inr"] == res["scenarios"]["expected"]["financials"]["net_investment_inr"]
    assert res["model_info"]["ml_model_used"] is False


def test_ula_option_for_one_kw_households() -> None:
    res = run_rooftop_solar_calculation(
        location="Puri",
        consumer_category="Domestic",
        sanctioned_load_kw=1.0,
        phase="1-Phase",
        proposed_capacity_kw=1.0,
        monthly_consumption_kwh=110.0,
    )
    ula = res["ula_option"]
    assert ula["eligible"] is True
    assert ula["consumer_upfront_inr"] == 5000.0
    assert ula["payback_period_years"] is not None and ula["payback_period_years"] < 2.0


def test_category_alignment_and_capacity_unit_fix() -> None:
    assert align_to_known_category("Domestic", ["lt domestic", "lt general purpose"]) == "lt domestic"
    assert align_to_known_category("Commercial", ["lt domestic", "lt general purpose"]) == "lt general purpose"
    assert align_to_known_category(" Bhubaneswar ", ["bhubaneswar", "cuttack"]) == "bhubaneswar"

    raw = pd.DataFrame({"installed_capacity": [3000.0, 2000.0, 5000.0]})
    canon = standardize_canonical_frame(raw, {"installed_capacity": "installed_capacity"})
    assert canon["installed_capacity"].tolist() == [3.0, 2.0, 5.0]


def test_discom_overview_fixes_capacity_months_and_test_leakage(tmp_path: Path) -> None:
    raw = tmp_path / "raw"
    (raw / "train").mkdir(parents=True)
    (raw / "test").mkdir(parents=True)
    rows = []
    for c in range(100):  # 100 consumers, all 3 kWp, all in one location: total must be 300 kWp
        for d in ("2026-01-05", "2026-01-20", "2026-02-11"):
            rows.append(
                {
                    "cons_code": f"C{c:03d}",
                    "pstng_date_new": d,
                    "location": "Cuttack",
                    "load": 4.0,
                    "installed_capacity": 3.0,
                    "import_units": 100.0,
                    "export_units": 150.0,
                    "tot_sol_gen_units_kwh": 330.0,
                    "gross_consumption": 280.0,
                }
            )
    pd.DataFrame(rows).to_parquet(raw / "train" / "rooftop_solar_monthly.parquet", index=False)
    test_rows = pd.DataFrame(rows[:5]).drop(columns=["tot_sol_gen_units_kwh", "gross_consumption"])
    test_rows["cons_code"] = "HIDDEN"
    test_rows.to_parquet(raw / "test" / "rooftop_solar_monthly.parquet", index=False)

    out = get_discom_overview(raw_dir=raw)
    assert out["mode"] == "live_dataset"
    assert out["summary"]["total_solar_consumers"] == 100  # hidden test consumer excluded
    assert out["summary"]["total_installed_capacity_kwp"] == 300.0
    assert out["by_division"][0]["capacity_kwp"] == 300.0
    assert [m["month"] for m in out["monthly_grid_exchange"]] == ["2026-01", "2026-02"]


def test_new_endpoints() -> None:
    locs = client.get("/api/v1/solar/locations").json()
    assert len(locs["locations"]) == 10
    assert len(locs["locations"][0]["monthly_yield_kwh_per_kwp"]) == 12
    card = client.get("/api/v1/solar/model-card").json()
    assert card["available"] is False


@pytest.fixture(scope="module")
def synthetic_workspace(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    root = tmp_path_factory.mktemp("synthetic_ws")
    data_dir = root / "synthetic"
    write_dataset(data_dir, consumers=60, seed=3)
    models_dir = root / "models"
    run_training_pipeline(
        raw_dir=data_dir,
        models_dir=models_dir,
        reports_dir=root / "reports",
        candidate_models=("lightgbm", "catboost"),
    )
    return {"data": data_dir, "models": models_dir, "root": root}


def test_synthetic_dataset_matches_s5_schema(synthetic_workspace: dict[str, Path]) -> None:
    data_dir = synthetic_workspace["data"]
    manifest = json.loads((data_dir / MANIFEST_NAME).read_text())
    assert manifest["synthetic"] is True
    train = pd.read_parquet(data_dir / "train" / "rooftop_solar_monthly.parquet")
    test = pd.read_parquet(data_dir / "test" / "rooftop_solar_monthly.parquet")
    assert {"cons_code", "pstng_date_new", "load", "installed_capacity", "import_units", "export_units",
            "tot_sol_gen_units_kwh", "gross_consumption"} <= set(train.columns)
    assert "tot_sol_gen_units_kwh" not in test.columns and "gross_consumption" not in test.columns
    assert int(test["pstng_date_new"].isna().sum()) == 2
    assert set(train["cons_code"]).isdisjoint(set(test["cons_code"]))


def test_training_on_synthetic_is_labelled_and_used_by_calculator(synthetic_workspace: dict[str, Path]) -> None:
    card = json.loads((synthetic_workspace["models"] / "model_card.json").read_text())
    assert card["is_synthetic"] is True
    assert card["split_strategy"] == "official_train_val_folders"

    res = run_rooftop_solar_calculation(
        location="Bhubaneswar",
        consumer_category="Domestic",
        sanctioned_load_kw=3.0,
        phase="1-Phase",
        proposed_capacity_kw=2.0,
        monthly_consumption_kwh=250.0,
        models_dir=synthetic_workspace["models"],
    )
    assert res["model_info"]["ml_model_used"] is True
    assert res["model_info"]["is_synthetic_training_data"] is True
    exp = res["scenarios"]["expected"]["annual_totals"]["solar_generation_kwh"]
    con = res["scenarios"]["conservative"]["annual_totals"]["solar_generation_kwh"]
    assert 0 < con <= exp


def test_submission_round_trip_scores_on_synthetic_answers(synthetic_workspace: dict[str, Path]) -> None:
    data_dir = synthetic_workspace["data"]
    out_csv = synthetic_workspace["root"] / "SYNTH_S5_predictions.csv"
    generate_s5_submission(
        test_file=data_dir / "test" / "rooftop_solar_monthly.parquet",
        output_csv=out_csv,
        models_dir=synthetic_workspace["models"],
    )
    result = score(out_csv, data_dir / "answers" / "synthetic_test_answers.parquet")
    assert result["keys_missing_in_submission"] == 0
    assert 0.0 <= result["wape"] < 0.5


def test_calculate_without_proposed_size_uses_recommendation() -> None:
    resp = client.post(
        "/api/v1/solar/calculate",
        json={"location": "Cuttack", "monthly_bill_inr": 1200, "consumer_category": "Domestic",
              "sanctioned_load_kw": 4, "phase": "1-Phase"},
    )
    assert resp.status_code == 200
    data = resp.json()
    rec = data["recommendation"]["capacity_kw"]
    assert data["inputs_resolved"]["proposed_capacity_kw"] == rec
    assert data["inputs_resolved"]["proposed_capacity_given"] is False
    assert data["warnings"] == []
