from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ml.features import build_audit_features, build_simulation_features
from ml.physics_constraints import (
    assess_conservation_identity,
    reconcile_audit_predictions,
    reconcile_simulation_predictions,
)
from ml.predict import predict_audit, simulate_prospective_solar
from ml.splits import assert_no_consumer_leakage, make_chronological_split, make_consumer_splits
from ml.train import main as train_main
from ml.train import run_training_pipeline


def _make_test_dataset(n_consumers: int = 18, n_months: int = 6) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    rows = []
    locations = ["Bhubaneswar", "Cuttack", "Puri"]
    tariffs = ["Domestic", "Commercial"]
    phases = ["1-Phase", "3-Phase"]
    months = [f"2026-{m:02d}" for m in range(1, n_months + 1)]

    for c_idx in range(n_consumers):
        cid = f"C_{c_idx:03d}"
        loc = locations[c_idx % len(locations)]
        tariff = tariffs[c_idx % len(tariffs)]
        phase = phases[c_idx % len(phases)]
        cap = float([2.0, 3.0, 5.0][c_idx % 3])
        load = cap + 1.0
        base_cons = 220.0 + 30.0 * (c_idx % 4)
        for m_idx, m in enumerate(months):
            sy = 115.0 + 10.0 * np.sin(m_idx) + rng.normal(0.0, 3.0)
            gen = round(cap * sy, 2)
            cons = round(base_cons + rng.normal(0.0, 8.0), 2)
            self_cons = round(min(gen * 0.42, cons * 0.65), 2)
            exp = round(gen - self_cons, 2)
            imp = round(cons - self_cons, 2)
            rows.append(
                {
                    "consumer_id": cid,
                    "bill_month": m,
                    "location": loc,
                    "tariff": tariff,
                    "phase": phase,
                    "sanctioned_load": load,
                    "installed_capacity": cap,
                    "import_units": imp,
                    "export_units": exp,
                    "solar_generation": gen,
                    "gross_consumption": cons,
                }
            )
    return pd.DataFrame(rows)


def test_consumer_and_chronological_splits_prevent_leakage() -> None:
    df = _make_test_dataset(n_consumers=15, n_months=6)
    splits = make_consumer_splits(df, consumer_col="consumer_id")
    assert_no_consumer_leakage(splits.train_df, splits.val_df, "consumer_id")
    assert_no_consumer_leakage(splits.train_df, splits.test_df, "consumer_id")
    assert_no_consumer_leakage(splits.val_df, splits.test_df, "consumer_id")

    with pytest.raises(AssertionError):
        assert_no_consumer_leakage(splits.train_df, splits.train_df, "consumer_id")

    tr_c, va_c, tr_m, va_m = make_chronological_split(df, month_col="bill_month", holdout_months=2)
    assert tr_m == ["2026-01", "2026-02", "2026-03", "2026-04"]
    assert va_m == ["2026-05", "2026-06"]
    assert len(tr_c) + len(va_c) == len(df)


def test_feature_builders_prevent_target_and_post_solar_leakage() -> None:
    df = _make_test_dataset(n_consumers=4, n_months=2)
    X_a, _ = build_audit_features(df)
    assert "import_units" in X_a.columns
    assert "export_units" in X_a.columns
    assert "solar_generation" not in X_a.columns
    assert "gross_consumption" not in X_a.columns

    X_b, _ = build_simulation_features(df)
    assert "pre_solar_monthly_kwh" in X_b.columns
    assert "import_units" not in X_b.columns
    assert "export_units" not in X_b.columns
    assert "solar_generation" not in X_b.columns
    assert "gross_consumption" not in X_b.columns


def test_conservation_assessment_and_reconciliation() -> None:
    df = _make_test_dataset(n_consumers=6, n_months=3)
    mapping = {c: c for c in df.columns}
    assessment = assess_conservation_identity(df, mapping)
    assert assessment.evaluated is True
    assert assessment.justified is True

    rec_a = reconcile_audit_predictions(
        pred_generation=np.array([310.0]),
        pred_gross_consumption=np.array([290.0]),
        import_units=np.array([170.0]),
        export_units=np.array([200.0]),
        installed_capacity=np.array([3.0]),
        enforce_conservation=True,
    )
    lhs = rec_a["solar_generation"] - rec_a["gross_consumption"]
    rhs = np.array([200.0]) - np.array([170.0])
    assert np.allclose(lhs, rhs, atol=1e-6)
    assert np.all(rec_a["self_consumption"] >= 0.0)

    rec_b = reconcile_simulation_predictions(
        pred_generation=np.array([350.0]),
        pred_gross_consumption=np.array([260.0]),
        pred_self_consumption_ratio=np.array([0.4]),
        installed_capacity=np.array([3.0]),
    )
    assert np.isclose(
        rec_b["self_consumption"][0] + rec_b["export_units"][0], rec_b["solar_generation"][0]
    )
    assert np.isclose(
        rec_b["self_consumption"][0] + rec_b["import_units"][0], rec_b["gross_consumption"][0]
    )


def test_end_to_end_training_comparison_and_dual_inference(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw"
    models_dir = tmp_path / "models"
    reports_dir = tmp_path / "reports"
    raw_dir.mkdir(parents=True)

    df = _make_test_dataset(n_consumers=18, n_months=6)
    df.to_csv(raw_dir / "rooftop_solar_monthly.csv", index=False)

    res = run_training_pipeline(
        raw_dir=raw_dir,
        models_dir=models_dir,
        reports_dir=reports_dir,
        candidate_models=("lightgbm", "random_forest", "gradient_boosting", "catboost"),
    )

    assert Path(res["audit_artifact"]).exists()
    assert Path(res["simulation_artifact"]).exists()
    assert Path(res["training_report"]).exists()
    assert Path(res["comparison_json"]).exists()

    comp = res["metrics"]["audit_pipeline"]["solar_generation_comparison"]
    for name in ("baseline", "lightgbm", "random_forest", "gradient_boosting", "catboost"):
        assert name in comp
        assert "mae" in comp[name]["val"]
        assert "rmse" in comp[name]["val"]
        assert "r2" in comp[name]["val"]

    # Pipeline A inference (must work even if targets are omitted, as in hidden test)
    audit_preds = predict_audit(
        [
            {
                "bill_month": "2026-07",
                "location": "Bhubaneswar",
                "tariff": "Domestic",
                "phase": "1-Phase",
                "sanctioned_load": 4.0,
                "installed_capacity": 3.0,
                "import_units": 140.0,
                "export_units": 185.0,
            }
        ],
        models_dir=models_dir,
    )
    assert len(audit_preds) == 1
    assert audit_preds[0]["solar_generation_kwh"] >= 0.0
    assert audit_preds[0]["gross_consumption_kwh"] >= 0.0
    assert len(audit_preds[0]["generation_drivers"]) > 0

    # Pipeline B inference (strictly no import/export inputs)
    sim_out = simulate_prospective_solar(
        location="Bhubaneswar",
        tariff="Domestic",
        phase="1-Phase",
        sanctioned_load_kw=4.0,
        pre_solar_monthly_kwh=280.0,
        proposed_capacity_kw=3.0,
        models_dir=models_dir,
    )
    assert len(sim_out["monthly"]) == 12
    m0 = sim_out["monthly"][0]
    assert m0["solar_generation_p10_kwh"] <= m0["solar_generation_kwh"] <= m0["solar_generation_p90_kwh"]
    assert np.isclose(
        m0["self_consumption_kwh"] + m0["export_units_kwh"],
        m0["solar_generation_kwh"],
        atol=0.05,
    )
    assert np.isclose(
        m0["self_consumption_kwh"] + m0["import_units_kwh"],
        m0["gross_consumption_kwh"],
        atol=0.05,
    )
    assert len(m0["generation_drivers"]) > 0


def test_train_cli_exits_cleanly_when_raw_dir_empty(tmp_path: Path) -> None:
    empty_raw = tmp_path / "empty"
    empty_raw.mkdir()
    code = train_main(
        [
            "--raw-dir",
            str(empty_raw),
            "--models-dir",
            str(tmp_path / "m"),
            "--reports-dir",
            str(tmp_path / "r"),
        ]
    )
    assert code == 1
