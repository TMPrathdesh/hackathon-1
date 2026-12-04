import time
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from app.main import app
from app.services.config_loader import load_assumptions_config, load_tariff_config
from app.services.financial_engine import build_financial_projections
from app.services.tariff_engine import calculate_monthly_bill
from ml.submit import generate_s5_submission
from ml.train import run_training_pipeline

client = TestClient(app)


def test_security_headers_present_on_api_responses() -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"
    assert resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"


def test_oerc_rebates_and_payback_edge_cases() -> None:
    cfg = load_tariff_config()
    domestic = cfg.tariffs["domestic_lt"]

    # 300 kWh @ 3 kW: energy=1420, fixed=60, duty=56.8 -> gross=1536.8
    # Digital rebate = 4% * 1420 = 56.8; e-bill rebate = 10 -> total = 1536.8 - 66.8 = 1470.0
    bill = calculate_monthly_bill(
        billed_units_kwh=300.0,
        sanctioned_load_kw=3.0,
        tariff_plan=domestic,
        apply_digital_rebate=True,
        apply_ebill_rebate=True,
    )
    assert bill.rebate_inr == 66.8
    assert bill.total_bill_inr == 1470.0

    assumptions = load_assumptions_config()
    sc = assumptions.scenarios["expected"]
    no_payback = build_financial_projections(
        year1_annual_savings_inr=100.0,
        year1_generation_kwh=100.0,
        proposed_capacity_kw=5.0,
        net_investment_inr=500000.0,
        scenario=sc,
    )
    assert no_payback["payback_period_years"] is None


def test_calculator_endpoint_latency_under_500ms() -> None:
    payload = {
        "location": "sambalpur",
        "monthly_consumption_kwh": 320.0,
        "consumer_category": "Domestic",
        "sanctioned_load_kw": 3.0,
        "phase": "1-Phase",
        "proposed_capacity_kw": 3.0,
    }
    t0 = time.perf_counter()
    resp = client.post("/api/v1/solar/calculate", json=payload)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert resp.status_code == 200
    assert elapsed_ms < 500.0


def test_portal_nested_parquet_and_s5_submission_with_empty_dates(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw"
    (raw_dir / "train").mkdir(parents=True)
    (raw_dir / "test").mkdir(parents=True)

    train_rows = []
    for c_idx in range(12):
        for m in range(1, 5):
            cap = 3.0 if c_idx % 2 == 0 else 2.0
            gen = cap * (112.0 + m * 3.0)
            cons = 260.0 + c_idx * 5.0
            self_c = min(gen * 0.4, cons * 0.6)
            train_rows.append(
                {
                    "cons_code": f"SOL{c_idx:06d}",
                    "pstng_date_new": f"2026-0{m}-10",
                    "location": "Bhubaneswar" if c_idx % 2 == 0 else "Cuttack",
                    "tariff": "Domestic",
                    "phase": "1-Phase",
                    "sanctioned_load": cap + 1.0,
                    "installed_capacity": cap,
                    "import_units": round(cons - self_c, 2),
                    "export_units": round(gen - self_c, 2),
                    "tot_sol_gen_units_kwh": round(gen, 2),
                    "gross_consumption": round(cons, 2),
                }
            )
    pd.DataFrame(train_rows).to_parquet(raw_dir / "train" / "rooftop_solar_monthly.parquet", index=False)

    # Test file mimics Data Guide Page 10/14: datetime64 dates, duplicate keys + 2 empty pstng_date_new rows
    test_df = pd.DataFrame(
        [
            {
                "cons_code": "SOL999001",
                "pstng_date_new": pd.Timestamp("2026-05-11"),
                "location": "Bhubaneswar",
                "tariff": "Domestic",
                "phase": "1-Phase",
                "sanctioned_load": 4.0,
                "installed_capacity": 3.0,
                "import_units": 120.0,
                "export_units": 190.0,
            },
            {
                "cons_code": "SOL999001",
                "pstng_date_new": pd.Timestamp("2026-05-11"),
                "location": "Bhubaneswar",
                "tariff": "Domestic",
                "phase": "1-Phase",
                "sanctioned_load": 4.0,
                "installed_capacity": 3.0,
                "import_units": 130.0,
                "export_units": 180.0,
            },
            {
                "cons_code": "SOL999002",
                "pstng_date_new": pd.NaT,
                "location": "Cuttack",
                "tariff": "Domestic",
                "phase": "1-Phase",
                "sanctioned_load": 3.0,
                "installed_capacity": 2.0,
                "import_units": 100.0,
                "export_units": 120.0,
            },
            {
                "cons_code": "SOL999003",
                "pstng_date_new": pd.NaT,
                "location": "Cuttack",
                "tariff": "Domestic",
                "phase": "1-Phase",
                "sanctioned_load": 3.0,
                "installed_capacity": 2.0,
                "import_units": 110.0,
                "export_units": 115.0,
            },
        ]
    )
    test_path = raw_dir / "test" / "rooftop_solar_monthly.parquet"
    test_df.to_parquet(test_path, index=False)

    models_dir = tmp_path / "models"
    reports_dir = tmp_path / "reports"
    run_training_pipeline(
        raw_dir=raw_dir,
        models_dir=models_dir,
        reports_dir=reports_dir,
        candidate_models=("lightgbm",),
    )

    out_csv = tmp_path / "TEAM01_S5_predictions.csv"
    generate_s5_submission(test_file=test_path, output_csv=out_csv, models_dir=models_dir)

    sub = pd.read_csv(out_csv, keep_default_na=False)
    assert list(sub.columns) == ["cons_code", "pstng_date_new", "pred_solar_gen_kwh"]
    assert len(sub) == 3  # 4 rows -> 3 distinct (cons_code, pstng_date_new) keys
    assert sub.loc[0, "pstng_date_new"] == "2026-05-11"  # strictly YYYY-MM-DD, no 00:00:00
    assert (sub["pstng_date_new"] == "").sum() == 2  # empty dates kept empty
    assert pd.to_numeric(sub["pred_solar_gen_kwh"]).ge(0).all()
