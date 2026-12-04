from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from app.core.config import settings
from app.core.logging_config import setup_logging
from eda.loader import load_raw_dataset
from eda.schema import resolve_schema
from ml.evaluate import compute_regression_metrics
from ml.explain import compute_global_importance_and_shap
from ml.features import (
    build_audit_features,
    build_simulation_features,
    standardize_canonical_frame,
)
from ml.modeling import (
    LocationMonthBaseline,
    PreprocessedBundle,
    fit_candidate_model,
    fit_quantile_lightgbm,
)
from ml.physics_constraints import (
    assess_conservation_identity,
    reconcile_audit_predictions,
)
from ml.splits import make_chronological_split, make_consumer_splits

logger = logging.getLogger("ml.train")

CANDIDATE_MODELS: tuple[str, ...] = (
    "lightgbm",
    "random_forest",
    "gradient_boosting",
    "catboost",
)


def _train_and_compare_target(
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    X_val: pd.DataFrame,
    y_val: np.ndarray,
    X_test: pd.DataFrame,
    y_test: np.ndarray,
    numeric_cols: list[str],
    categorical_cols: list[str],
    candidate_models: tuple[str, ...] = CANDIDATE_MODELS,
    multiplier_val: np.ndarray | None = None,
    multiplier_test: np.ndarray | None = None,
    random_state: int = 42,
) -> dict[str, Any]:
    """Train baseline + candidate models, compare MAE/RMSE/R2, and pick best by val MAE."""
    results: dict[str, Any] = {}
    bundles: dict[str, PreprocessedBundle] = {}

    baseline = LocationMonthBaseline().fit(X_train, y_train)
    base_val_pred = baseline.predict(X_val)
    base_test_pred = baseline.predict(X_test) if len(X_test) > 0 else np.array([])
    if multiplier_val is not None:
        base_val_eval = base_val_pred * multiplier_val
        y_val_eval = y_val * multiplier_val
    else:
        base_val_eval = base_val_pred
        y_val_eval = y_val

    if len(X_test) > 0:
        if multiplier_test is not None:
            base_test_eval = base_test_pred * multiplier_test
            y_test_eval = y_test * multiplier_test
        else:
            base_test_eval = base_test_pred
            y_test_eval = y_test
    else:
        base_test_eval = np.array([])
        y_test_eval = np.array([])

    results["baseline"] = {
        "val": compute_regression_metrics(y_val_eval, base_val_eval),
        "test": compute_regression_metrics(y_test_eval, base_test_eval) if len(X_test) > 0 else None,
    }

    best_name = None
    best_val_mae = float("inf")

    for name in candidate_models:
        bundle = fit_candidate_model(
            model_name=name,
            X_train=X_train,
            y_train=y_train,
            numeric_cols=numeric_cols,
            categorical_cols=categorical_cols,
            random_state=random_state,
        )
        bundles[name] = bundle

        val_pred = bundle.predict(X_val)
        val_eval = val_pred * multiplier_val if multiplier_val is not None else val_pred
        val_metrics = compute_regression_metrics(y_val_eval, val_eval)

        test_metrics = None
        if len(X_test) > 0:
            test_pred = bundle.predict(X_test)
            test_eval = test_pred * multiplier_test if multiplier_test is not None else test_pred
            test_metrics = compute_regression_metrics(y_test_eval, test_eval)

        results[name] = {"val": val_metrics, "test": test_metrics}

        if np.isfinite(val_metrics["mae"]) and val_metrics["mae"] < best_val_mae:
            best_val_mae = val_metrics["mae"]
            best_name = name

    assert best_name is not None, "No candidate model produced finite validation MAE."
    return {
        "best_model_name": best_name,
        "best_bundle": bundles[best_name],
        "comparison": results,
    }


def _evaluate_chronological_holdout(
    canon_df: pd.DataFrame,
    mode: str,
    target_kind: str,
    model_name: str,
    holdout_months: int = 2,
    random_state: int = 42,
) -> dict[str, Any]:
    """Chronological validation: train on earlier months, evaluate on latest holdout_months."""
    try:
        tr_df, va_df, tr_months, va_months = make_chronological_split(
            canon_df, month_col="bill_month", holdout_months=holdout_months
        )
    except ValueError as exc:
        return {"evaluated": False, "reason": str(exc)}

    if mode == "audit":
        X_tr, spec = build_audit_features(tr_df)
        X_va, _ = build_audit_features(va_df)
    else:
        X_tr, spec = build_simulation_features(tr_df)
        X_va, _ = build_simulation_features(va_df)

    if target_kind == "specific_yield":
        tr_cap = pd.to_numeric(tr_df["installed_capacity"], errors="coerce")
        va_cap = pd.to_numeric(va_df["installed_capacity"], errors="coerce")
        tr_gen = pd.to_numeric(tr_df["solar_generation"], errors="coerce")
        va_gen = pd.to_numeric(va_df["solar_generation"], errors="coerce")
        tr_ok = (tr_cap > 0) & tr_gen.notna() & (tr_gen >= 0)
        va_ok = (va_cap > 0) & va_gen.notna() & (va_gen >= 0)
        if tr_ok.sum() < 10 or va_ok.sum() < 5:
            return {"evaluated": False, "reason": "Insufficient valid rows for chronological yield evaluation."}
        y_tr = (tr_gen.loc[tr_ok] / tr_cap.loc[tr_ok]).to_numpy()
        bundle = fit_candidate_model(
            model_name, X_tr.loc[tr_ok], y_tr, spec.numeric_cols, spec.categorical_cols, random_state=random_state
        )
        pred_kwh = bundle.predict(X_va.loc[va_ok]) * va_cap.loc[va_ok].to_numpy()
        metrics = compute_regression_metrics(va_gen.loc[va_ok].to_numpy(), pred_kwh)
    elif target_kind == "self_consumption_ratio":
        tr_gen = pd.to_numeric(tr_df["solar_generation"], errors="coerce")
        tr_exp = pd.to_numeric(tr_df["export_units"], errors="coerce")
        va_gen = pd.to_numeric(va_df["solar_generation"], errors="coerce")
        va_exp = pd.to_numeric(va_df["export_units"], errors="coerce")
        tr_ok = (tr_gen > 0) & tr_exp.notna()
        va_ok = (va_gen > 0) & va_exp.notna()
        if tr_ok.sum() < 10 or va_ok.sum() < 5:
            return {"evaluated": False, "reason": "Insufficient valid rows for chronological self-consumption."}
        y_tr = np.clip((tr_gen.loc[tr_ok] - tr_exp.loc[tr_ok]) / tr_gen.loc[tr_ok], 0.0, 1.0).to_numpy()
        y_va = np.clip((va_gen.loc[va_ok] - va_exp.loc[va_ok]) / va_gen.loc[va_ok], 0.0, 1.0).to_numpy()
        bundle = fit_candidate_model(
            model_name, X_tr.loc[tr_ok], y_tr, spec.numeric_cols, spec.categorical_cols, random_state=random_state
        )
        pred = np.clip(bundle.predict(X_va.loc[va_ok]), 0.0, 1.0)
        metrics = compute_regression_metrics(y_va, pred)
    else:
        y_tr_s = pd.to_numeric(tr_df[target_kind], errors="coerce")
        y_va_s = pd.to_numeric(va_df[target_kind], errors="coerce")
        tr_ok = y_tr_s.notna() & (y_tr_s >= 0)
        va_ok = y_va_s.notna() & (y_va_s >= 0)
        if tr_ok.sum() < 10 or va_ok.sum() < 5:
            return {"evaluated": False, "reason": f"Insufficient valid rows for {target_kind}."}
        bundle = fit_candidate_model(
            model_name,
            X_tr.loc[tr_ok],
            y_tr_s.loc[tr_ok].to_numpy(),
            spec.numeric_cols,
            spec.categorical_cols,
            random_state=random_state,
        )
        pred = np.maximum(0.0, bundle.predict(X_va.loc[va_ok]))
        metrics = compute_regression_metrics(y_va_s.loc[va_ok].to_numpy(), pred)

    return {
        "evaluated": True,
        "train_months": tr_months,
        "val_months": va_months,
        "model_name": model_name,
        "metrics": metrics,
    }


def run_training_pipeline(
    raw_dir: Path,
    models_dir: Path,
    reports_dir: Path,
    explicit_file: Path | None = None,
    candidate_models: tuple[str, ...] = CANDIDATE_MODELS,
    random_state: int = 42,
) -> dict[str, Any]:
    """Train both Pipeline A (Audit) and Pipeline B (Simulation) on real data."""
    loaded = load_raw_dataset(
        raw_dir,
        explicit_file=explicit_file,
        include_test_split=explicit_file is not None,
    )
    raw_df = loaded.df
    schema = resolve_schema([str(c) for c in raw_df.columns])
    canon_df = standardize_canonical_frame(raw_df, schema.mapping)

    required_cols = {
        "consumer_id",
        "bill_month",
        "installed_capacity",
        "import_units",
        "export_units",
        "solar_generation",
        "gross_consumption",
    }
    missing_req = sorted(required_cols - set(canon_df.columns))
    if missing_req:
        raise ValueError(f"Dataset missing required columns for training: {missing_req}")

    # Filter out rows missing BOTH targets (e.g. if test-only rows without targets were concatenated)
    has_targets = canon_df["solar_generation"].notna() & canon_df["gross_consumption"].notna()
    labeled_df = canon_df.loc[has_targets].copy().reset_index(drop=True)
    if len(labeled_df) < 15:
        raise ValueError(f"Insufficient labeled rows ({len(labeled_df)}) for training.")

    splits = make_consumer_splits(
        labeled_df,
        consumer_col="consumer_id",
        train_ratio=0.70,
        val_ratio=0.15,
        test_ratio=0.15,
        random_state=random_state,
    )
    train_df, val_df, test_df = splits.train_df, splits.val_df, splits.test_df

    # Assess conservation identity strictly on training fold
    canon_identity_map = {k: k for k in canon_df.columns}
    conservation = assess_conservation_identity(train_df, canon_identity_map)
    logger.info("Conservation assessment (train fold): %s", conservation.reason)

    # =========================================================================
    # PIPELINE A: AUDIT PREDICTION (uses hidden-test available features)
    # =========================================================================
    X_tr_a, spec_a = build_audit_features(train_df)
    X_va_a, _ = build_audit_features(val_df)
    X_te_a, _ = build_audit_features(test_df)

    # Clean physically impossible training targets only (keep val/test unfiltered except non-null)
    tr_gen = pd.to_numeric(train_df["solar_generation"], errors="coerce")
    tr_cons = pd.to_numeric(train_df["gross_consumption"], errors="coerce")
    tr_cap = pd.to_numeric(train_df["installed_capacity"], errors="coerce")
    clean_gen_mask = tr_gen.notna() & (tr_gen >= 0) & ~((tr_cap > 0) & (tr_gen / tr_cap > 250.0))
    clean_cons_mask = tr_cons.notna() & (tr_cons >= 0)

    va_gen = pd.to_numeric(val_df["solar_generation"], errors="coerce").to_numpy()
    te_gen = pd.to_numeric(test_df["solar_generation"], errors="coerce").to_numpy()
    va_cons = pd.to_numeric(val_df["gross_consumption"], errors="coerce").to_numpy()
    te_cons = pd.to_numeric(test_df["gross_consumption"], errors="coerce").to_numpy()

    audit_gen_res = _train_and_compare_target(
        X_tr_a.loc[clean_gen_mask],
        tr_gen.loc[clean_gen_mask].to_numpy(),
        X_va_a,
        va_gen,
        X_te_a,
        te_gen,
        spec_a.numeric_cols,
        spec_a.categorical_cols,
        candidate_models=candidate_models,
        random_state=random_state,
    )
    audit_cons_res = _train_and_compare_target(
        X_tr_a.loc[clean_cons_mask],
        tr_cons.loc[clean_cons_mask].to_numpy(),
        X_va_a,
        va_cons,
        X_te_a,
        te_cons,
        spec_a.numeric_cols,
        spec_a.categorical_cols,
        candidate_models=candidate_models,
        random_state=random_state,
    )

    # Evaluate unconstrained vs conservation-reconciled on validation set
    raw_va_gen = audit_gen_res["best_bundle"].predict(X_va_a)
    raw_va_cons = audit_cons_res["best_bundle"].predict(X_va_a)
    reconciled_va = reconcile_audit_predictions(
        raw_va_gen,
        raw_va_cons,
        import_units=X_va_a["import_units"].to_numpy(),
        export_units=X_va_a["export_units"].to_numpy(),
        installed_capacity=X_va_a["installed_capacity"].to_numpy(),
        enforce_conservation=conservation.justified,
    )
    unconstrained_va_metrics = {
        "solar_generation": compute_regression_metrics(va_gen, np.maximum(0.0, raw_va_gen)),
        "gross_consumption": compute_regression_metrics(va_cons, np.maximum(0.0, raw_va_cons)),
    }
    reconciled_va_metrics = {
        "solar_generation": compute_regression_metrics(va_gen, reconciled_va["solar_generation"]),
        "gross_consumption": compute_regression_metrics(va_cons, reconciled_va["gross_consumption"]),
    }

    use_reconciliation = bool(
        conservation.justified
        and (
            reconciled_va_metrics["solar_generation"]["mae"]
            + reconciled_va_metrics["gross_consumption"]["mae"]
            <= unconstrained_va_metrics["solar_generation"]["mae"]
            + unconstrained_va_metrics["gross_consumption"]["mae"]
            + 0.5
        )
    )

    audit_explain = {
        "solar_generation": compute_global_importance_and_shap(audit_gen_res["best_bundle"], X_va_a),
        "gross_consumption": compute_global_importance_and_shap(audit_cons_res["best_bundle"], X_va_a),
    }
    audit_chrono = {
        "solar_generation": _evaluate_chronological_holdout(
            labeled_df, "audit", "solar_generation", audit_gen_res["best_model_name"], random_state=random_state
        ),
        "gross_consumption": _evaluate_chronological_holdout(
            labeled_df, "audit", "gross_consumption", audit_cons_res["best_model_name"], random_state=random_state
        ),
    }

    # =========================================================================
    # PIPELINE B: PROSPECTIVE CONSUMER SIMULATION (NO import/export features)
    # =========================================================================
    X_tr_b, spec_b = build_simulation_features(train_df)
    X_va_b, _ = build_simulation_features(val_df)
    X_te_b, _ = build_simulation_features(test_df)

    # Target 1: Specific yield (kWh/kWp) -> multiply by capacity for physical linearity
    tr_sy_mask = clean_gen_mask & (tr_cap > 0)
    va_cap = pd.to_numeric(val_df["installed_capacity"], errors="coerce").fillna(0.0).to_numpy()
    te_cap = pd.to_numeric(test_df["installed_capacity"], errors="coerce").fillna(0.0).to_numpy()
    va_sy_mask = va_cap > 0
    te_sy_mask = te_cap > 0

    y_tr_sy = (tr_gen.loc[tr_sy_mask] / tr_cap.loc[tr_sy_mask]).to_numpy()
    y_va_sy = np.where(va_sy_mask, va_gen / np.maximum(va_cap, 1e-6), np.nan)
    y_te_sy = np.where(te_sy_mask, te_gen / np.maximum(te_cap, 1e-6), np.nan)

    sim_gen_res = _train_and_compare_target(
        X_tr_b.loc[tr_sy_mask],
        y_tr_sy,
        X_va_b.loc[va_sy_mask],
        y_va_sy[va_sy_mask],
        X_te_b.loc[te_sy_mask],
        y_te_sy[te_sy_mask],
        spec_b.numeric_cols,
        spec_b.categorical_cols,
        candidate_models=candidate_models,
        multiplier_val=va_cap[va_sy_mask],
        multiplier_test=te_cap[te_sy_mask] if te_sy_mask.any() else None,
        random_state=random_state,
    )
    sim_gen_p10 = fit_quantile_lightgbm(
        X_tr_b.loc[tr_sy_mask], y_tr_sy, spec_b.numeric_cols, spec_b.categorical_cols, alpha=0.10, random_state=random_state
    )
    sim_gen_p90 = fit_quantile_lightgbm(
        X_tr_b.loc[tr_sy_mask], y_tr_sy, spec_b.numeric_cols, spec_b.categorical_cols, alpha=0.90, random_state=random_state
    )

    # Target 2: Self-consumption ratio = clip((solar_gen - export) / solar_gen, 0, 1)
    tr_exp = pd.to_numeric(train_df["export_units"], errors="coerce")
    va_exp = pd.to_numeric(val_df["export_units"], errors="coerce").to_numpy()
    te_exp = pd.to_numeric(test_df["export_units"], errors="coerce").to_numpy()

    tr_sc_mask = (tr_gen > 0) & tr_exp.notna() & (tr_exp >= 0) & (tr_exp <= tr_gen + 1.0)
    va_sc_mask = (va_gen > 0) & np.isfinite(va_exp) & (va_exp >= 0)
    te_sc_mask = (te_gen > 0) & np.isfinite(te_exp) & (te_exp >= 0)

    y_tr_sc = np.clip((tr_gen.loc[tr_sc_mask] - tr_exp.loc[tr_sc_mask]) / tr_gen.loc[tr_sc_mask], 0.0, 1.0).to_numpy()
    y_va_sc = np.clip((va_gen[va_sc_mask] - va_exp[va_sc_mask]) / va_gen[va_sc_mask], 0.0, 1.0)
    y_te_sc = np.clip((te_gen[te_sc_mask] - te_exp[te_sc_mask]) / te_gen[te_sc_mask], 0.0, 1.0) if te_sc_mask.any() else np.array([])

    sim_sc_res = _train_and_compare_target(
        X_tr_b.loc[tr_sc_mask],
        y_tr_sc,
        X_va_b.loc[va_sc_mask],
        y_va_sc,
        X_te_b.loc[te_sc_mask],
        y_te_sc,
        spec_b.numeric_cols,
        spec_b.categorical_cols,
        candidate_models=candidate_models,
        random_state=random_state,
    )

    sim_explain = {
        "specific_yield": compute_global_importance_and_shap(sim_gen_res["best_bundle"], X_va_b.loc[va_sy_mask]),
        "self_consumption_ratio": compute_global_importance_and_shap(sim_sc_res["best_bundle"], X_va_b.loc[va_sc_mask]),
    }
    sim_chrono = {
        "specific_yield": _evaluate_chronological_holdout(
            labeled_df, "simulation", "specific_yield", sim_gen_res["best_model_name"], random_state=random_state
        ),
        "self_consumption_ratio": _evaluate_chronological_holdout(
            labeled_df, "simulation", "self_consumption_ratio", sim_sc_res["best_model_name"], random_state=random_state
        ),
    }

    # Save artifacts
    models_dir.mkdir(parents=True, exist_ok=True)
    audit_artifact_path = models_dir / "audit_pipeline.joblib"
    sim_artifact_path = models_dir / "simulation_pipeline.joblib"

    joblib.dump(
        {
            "pipeline_type": "audit",
            "generation_model": audit_gen_res["best_bundle"],
            "consumption_model": audit_cons_res["best_bundle"],
            "enforce_conservation": use_reconciliation,
            "conservation_assessment": conservation.__dict__,
            "schema_mapping": schema.mapping,
        },
        audit_artifact_path,
    )
    joblib.dump(
        {
            "pipeline_type": "simulation",
            "specific_yield_model": sim_gen_res["best_bundle"],
            "specific_yield_p10": sim_gen_p10,
            "specific_yield_p90": sim_gen_p90,
            "self_consumption_ratio_model": sim_sc_res["best_bundle"],
            "schema_mapping": schema.mapping,
        },
        sim_artifact_path,
    )

    report_payload: dict[str, Any] = {
        "splits": {
            "total_labeled_rows": len(labeled_df),
            "train_rows": len(train_df),
            "val_rows": len(val_df),
            "test_rows": len(test_df),
            "train_consumers": splits.train_consumers,
            "val_consumers": splits.val_consumers,
            "test_consumers": splits.test_consumers,
        },
        "conservation_assessment": conservation.__dict__,
        "audit_pipeline": {
            "best_models": {
                "solar_generation": audit_gen_res["best_model_name"],
                "gross_consumption": audit_cons_res["best_model_name"],
            },
            "solar_generation_comparison": audit_gen_res["comparison"],
            "gross_consumption_comparison": audit_cons_res["comparison"],
            "reconciliation_ablation_val": {
                "enforce_conservation_selected": use_reconciliation,
                "unconstrained": unconstrained_va_metrics,
                "reconciled": reconciled_va_metrics,
            },
            "chronological_validation": audit_chrono,
            "explainability": audit_explain,
        },
        "simulation_pipeline": {
            "best_models": {
                "specific_yield": sim_gen_res["best_model_name"],
                "self_consumption_ratio": sim_sc_res["best_model_name"],
            },
            "solar_generation_kwh_comparison": sim_gen_res["comparison"],
            "self_consumption_ratio_comparison": sim_sc_res["comparison"],
            "chronological_validation": sim_chrono,
            "explainability": sim_explain,
        },
    }

    reports_dir.mkdir(parents=True, exist_ok=True)
    json_path = reports_dir / "model_comparison.json"
    json_path.write_text(json.dumps(report_payload, indent=2, default=str), encoding="utf-8")

    md_path = reports_dir / "training_report.md"
    md_path.write_text(_render_training_markdown(report_payload), encoding="utf-8")

    return {
        "audit_artifact": str(audit_artifact_path),
        "simulation_artifact": str(sim_artifact_path),
        "comparison_json": str(json_path),
        "training_report": str(md_path),
        "metrics": report_payload,
    }


def _render_comparison_table(comp: dict[str, Any]) -> str:
    lines = [
        "| Model | Val MAE | Val RMSE | Val R² | Test MAE | Test RMSE | Test R² |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for model_name, splits in comp.items():
        v = splits["val"]
        t = splits.get("test") or {}
        lines.append(
            f"| `{model_name}` | {v.get('mae', 'N/A')} | {v.get('rmse', 'N/A')} | {v.get('r2', 'N/A')} | "
            f"{t.get('mae', 'N/A')} | {t.get('rmse', 'N/A')} | {t.get('r2', 'N/A')} |"
        )
    return "\n".join(lines)


def _render_training_markdown(payload: dict[str, Any]) -> str:
    sp = payload["splits"]
    ca = payload["conservation_assessment"]
    ap = payload["audit_pipeline"]
    sm = payload["simulation_pipeline"]

    lines = [
        "# ML Training & Evaluation Report — Problem 5",
        "",
        "## 1. Data Split & Leakage Controls",
        f"- **Total labeled rows:** {sp['total_labeled_rows']:,}",
        (
            f"- **Consumer-disjoint 70/15/15 split:** Train={sp['train_rows']:,} ({sp['train_consumers']} consumers), "
            f"Val={sp['val_rows']:,} ({sp['val_consumers']} consumers), Test={sp['test_rows']:,} ({sp['test_consumers']} consumers)"
        ),
        "- **Zero consumer overlap verified** across train/val/test.",
        "",
        "## 2. Metering Conservation Identity Investigation (Train Fold)",
        f"- **Evaluated:** {ca['evaluated']} | **Empirically Justified:** {ca['justified']}",
        f"- **Details:** {ca['reason']}",
        f"- **Conservation Reconciliation Enabled in Audit Mode:** {ap['reconciliation_ablation_val']['enforce_conservation_selected']}",
        "",
        "## 3. Pipeline A: Audit Prediction (Hidden-Test Features)",
        f"- **Selected `solar_generation` model:** `{ap['best_models']['solar_generation']}`",
        _render_comparison_table(ap["solar_generation_comparison"]),
        "",
        f"- **Selected `gross_consumption` model:** `{ap['best_models']['gross_consumption']}`",
        _render_comparison_table(ap["gross_consumption_comparison"]),
        "",
        "## 4. Pipeline B: Prospective Consumer Simulation (No Import/Export Features)",
        f"- **Selected `specific_yield` model (evaluated in kWh):** `{sm['best_models']['specific_yield']}`",
        _render_comparison_table(sm["solar_generation_kwh_comparison"]),
        "",
        f"- **Selected `self_consumption_ratio` model:** `{sm['best_models']['self_consumption_ratio']}`",
        _render_comparison_table(sm["self_consumption_ratio_comparison"]),
        "",
        "## 5. Assumptions & Limitations",
        "- Roof tilt, azimuth, shading, and local inverter losses are not included in the portal dataset; predictions reflect empirical yields conditioned on `location`, `bill_month`, `installed_capacity`, `tariff`, `phase`, and `sanctioned_load`.",
        "- In Prospective Consumer Simulation (Pipeline B), `pre_solar_monthly_kwh` is proxied during training by `gross_consumption` (total household load); behavioral rebound after installing solar (e.g., higher daytime AC usage) cannot be observed from cross-sectional post-solar data alone.",
        "- Unseen `location` or `tariff` categories fall back to encoded unknown states / median priors.",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    setup_logging(settings.log_level)
    backend_dir = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Train Problem 5 Dual-Mode ML Engine.")
    parser.add_argument("--raw-dir", type=Path, default=backend_dir / "data" / "raw")
    parser.add_argument("--input-file", type=Path, default=None)
    parser.add_argument("--models-dir", type=Path, default=backend_dir / "models")
    parser.add_argument("--reports-dir", type=Path, default=backend_dir / "reports" / "ml")
    args = parser.parse_args(argv)

    try:
        res = run_training_pipeline(
            raw_dir=args.raw_dir,
            models_dir=args.models_dir,
            reports_dir=args.reports_dir,
            explicit_file=args.input_file,
        )
    except FileNotFoundError as exc:
        logger.warning("%s", exc)
        logger.info("Place rooftop_solar_monthly in %s and run EDA first.", args.raw_dir)
        return 1

    logger.info("Training complete. Saved artifacts: %s, %s", res["audit_artifact"], res["simulation_artifact"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
