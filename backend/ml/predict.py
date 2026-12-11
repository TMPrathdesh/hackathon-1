from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from ml.explain import explain_single_prediction
from ml.features import align_to_known_category, build_audit_features, build_simulation_features
from ml.physics_constraints import (
    reconcile_audit_predictions,
    reconcile_simulation_predictions,
)

DEFAULT_MODELS_DIR = Path(__file__).resolve().parents[1] / "models"


@lru_cache(maxsize=8)
def _load_cached(path_str: str, mtime_ns: int) -> dict[str, Any]:
    return joblib.load(path_str)


def _load_bundle(path: Path, label: str) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"{label} model artifact not found at {path}. Train models first.")
    return _load_cached(str(path), path.stat().st_mtime_ns)


def load_audit_bundle(models_dir: Path = DEFAULT_MODELS_DIR) -> dict[str, Any]:
    return _load_bundle(models_dir / "audit_pipeline.joblib", "Audit")


def load_simulation_bundle(models_dir: Path = DEFAULT_MODELS_DIR) -> dict[str, Any]:
    return _load_bundle(models_dir / "simulation_pipeline.joblib", "Simulation")


def load_model_card(models_dir: Path = DEFAULT_MODELS_DIR) -> dict[str, Any] | None:
    path = models_dir / "model_card.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _align_inputs(frame: pd.DataFrame, bundle: dict[str, Any]) -> pd.DataFrame:
    """Map user-facing category labels onto the spellings seen during training."""
    known = bundle.get("known_categories") or {}
    out = frame.copy()
    for col in ("location", "tariff", "phase"):
        if col in out.columns:
            out[col] = [align_to_known_category(v, known.get(col)) for v in out[col]]
    return out


def predict_audit(
    records: pd.DataFrame | list[dict[str, Any]],
    models_dir: Path = DEFAULT_MODELS_DIR,
    include_explanations: bool = True,
    top_k_drivers: int = 5,
) -> list[dict[str, Any]]:
    """Pipeline A inference: predict solar generation, gross consumption & self-consumption."""
    bundle = load_audit_bundle(models_dir)
    canon_df = pd.DataFrame(records) if isinstance(records, list) else records.copy()

    # Enforce no accidental target leakage from incoming DataFrame
    for forbidden in ("solar_generation", "gross_consumption"):
        if forbidden in canon_df.columns:
            canon_df = canon_df.drop(columns=[forbidden])

    canon_df = _align_inputs(canon_df, bundle)
    X_audit, _ = build_audit_features(canon_df)
    raw_gen = bundle["generation_model"].predict(X_audit)
    raw_cons = bundle["consumption_model"].predict(X_audit)

    reconciled = reconcile_audit_predictions(
        pred_generation=raw_gen,
        pred_gross_consumption=raw_cons,
        import_units=X_audit["import_units"].to_numpy(),
        export_units=X_audit["export_units"].to_numpy(),
        installed_capacity=X_audit["installed_capacity"].to_numpy(),
        enforce_conservation=bool(bundle.get("enforce_conservation", False)),
    )

    outputs: list[dict[str, Any]] = []
    for idx in range(len(X_audit)):
        row_out: dict[str, Any] = {
            "solar_generation_kwh": round(float(reconciled["solar_generation"][idx]), 3),
            "gross_consumption_kwh": round(float(reconciled["gross_consumption"][idx]), 3),
            "self_consumption_kwh": round(float(reconciled["self_consumption"][idx]), 3),
            "conservation_enforced": bool(bundle.get("enforce_conservation", False)),
        }
        if include_explanations:
            row_df = X_audit.iloc[[idx]]
            row_out["generation_drivers"] = explain_single_prediction(
                bundle["generation_model"], row_df, top_k=top_k_drivers
            )
            row_out["consumption_drivers"] = explain_single_prediction(
                bundle["consumption_model"], row_df, top_k=top_k_drivers
            )
        outputs.append(row_out)
    return outputs


def simulate_prospective_solar(
    location: str,
    tariff: str,
    phase: str,
    sanctioned_load_kw: float,
    pre_solar_monthly_kwh: float,
    proposed_capacity_kw: float,
    bill_months: list[str] | None = None,
    models_dir: Path = DEFAULT_MODELS_DIR,
    include_explanations: bool = True,
    top_k_drivers: int = 5,
) -> dict[str, Any]:
    """Pipeline B inference: simulate monthly generation, self-consumption, import, and export."""
    bundle = load_simulation_bundle(models_dir)
    months = bill_months or [f"2026-{m:02d}" for m in range(1, 13)]

    sim_df = pd.DataFrame(
        [
            {
                "bill_month": m,
                "location": location,
                "tariff": tariff,
                "phase": phase,
                "sanctioned_load": sanctioned_load_kw,
                "pre_solar_monthly_kwh": pre_solar_monthly_kwh,
                "installed_capacity": proposed_capacity_kw,
            }
            for m in months
        ]
    )

    sim_df = _align_inputs(sim_df, bundle)
    X_sim, _ = build_simulation_features(sim_df, pre_solar_col="pre_solar_monthly_kwh")
    cap_arr = X_sim["installed_capacity"].to_numpy()

    sy_expected = np.maximum(0.0, bundle["specific_yield_model"].predict(X_sim))
    sy_p10 = np.maximum(0.0, bundle["specific_yield_p10"].predict(X_sim))
    sy_p90 = np.maximum(0.0, bundle["specific_yield_p90"].predict(X_sim))

    gen_expected = sy_expected * cap_arr
    gen_p10 = np.minimum(sy_p10 * cap_arr, gen_expected)
    gen_p90 = np.maximum(sy_p90 * cap_arr, gen_expected)

    sc_ratio = np.clip(bundle["self_consumption_ratio_model"].predict(X_sim), 0.0, 1.0)
    gross_cons = np.full(len(X_sim), float(pre_solar_monthly_kwh), dtype=float)

    reconciled = reconcile_simulation_predictions(
        pred_generation=gen_expected,
        pred_gross_consumption=gross_cons,
        pred_self_consumption_ratio=sc_ratio,
        installed_capacity=cap_arr,
    )

    monthly_results: list[dict[str, Any]] = []
    for idx, m in enumerate(months):
        gen_val = float(reconciled["solar_generation"][idx])
        item: dict[str, Any] = {
            "bill_month": m,
            "solar_generation_kwh": round(gen_val, 2),
            "solar_generation_p10_kwh": round(float(gen_p10[idx]), 2),
            "solar_generation_p90_kwh": round(float(gen_p90[idx]), 2),
            "gross_consumption_kwh": round(float(reconciled["gross_consumption"][idx]), 2),
            "self_consumption_kwh": round(float(reconciled["self_consumption"][idx]), 2),
            "import_units_kwh": round(float(reconciled["import_units"][idx]), 2),
            "export_units_kwh": round(float(reconciled["export_units"][idx]), 2),
            "self_consumption_ratio": round(
                float(reconciled["self_consumption"][idx] / gen_val) if gen_val > 0 else 0.0, 4
            ),
        }
        if include_explanations and idx == 0:
            item["generation_drivers"] = explain_single_prediction(
                bundle["specific_yield_model"], X_sim.iloc[[idx]], top_k=top_k_drivers
            )
            item["self_consumption_drivers"] = explain_single_prediction(
                bundle["self_consumption_ratio_model"], X_sim.iloc[[idx]], top_k=top_k_drivers
            )
        monthly_results.append(item)

    return {
        "pipeline": "simulation",
        "inputs": {
            "location": location,
            "tariff": tariff,
            "phase": phase,
            "sanctioned_load_kw": sanctioned_load_kw,
            "pre_solar_monthly_kwh": pre_solar_monthly_kwh,
            "proposed_capacity_kw": proposed_capacity_kw,
        },
        "annual_summary": {
            "solar_generation_kwh": round(sum(r["solar_generation_kwh"] for r in monthly_results), 2),
            "gross_consumption_kwh": round(sum(r["gross_consumption_kwh"] for r in monthly_results), 2),
            "self_consumption_kwh": round(sum(r["self_consumption_kwh"] for r in monthly_results), 2),
            "import_units_kwh": round(sum(r["import_units_kwh"] for r in monthly_results), 2),
            "export_units_kwh": round(sum(r["export_units_kwh"] for r in monthly_results), 2),
        },
        "monthly": monthly_results,
    }


def simulate_generation_batch(
    location: str,
    tariff: str,
    phase: str,
    sanctioned_load_kw: float,
    monthly_consumption_kwh: list[float],
    bill_months: list[str],
    capacities_kw: list[float],
    models_dir: Path = DEFAULT_MODELS_DIR,
    explain_capacity_kw: float | None = None,
    top_k_drivers: int = 6,
) -> dict[str, Any]:
    """Pipeline B for many candidate system sizes in one vectorised pass.

    Returns, per capacity, 12-month arrays of expected (P50), P10 and P90 generation in kWh and
    the predicted self-consumption ratio, plus SHAP drivers for one chosen capacity.
    """
    bundle = load_simulation_bundle(models_dir)
    if len(monthly_consumption_kwh) != len(bill_months):
        raise ValueError("monthly_consumption_kwh and bill_months must have the same length.")

    rows = [
        {
            "bill_month": m,
            "location": location,
            "tariff": tariff,
            "phase": phase,
            "sanctioned_load": sanctioned_load_kw,
            "pre_solar_monthly_kwh": cons,
            "installed_capacity": cap,
        }
        for cap in capacities_kw
        for m, cons in zip(bill_months, monthly_consumption_kwh)
    ]
    frame = _align_inputs(pd.DataFrame(rows), bundle)
    X_sim, _ = build_simulation_features(frame, pre_solar_col="pre_solar_monthly_kwh")
    cap_arr = X_sim["installed_capacity"].to_numpy()

    sy50 = np.maximum(0.0, bundle["specific_yield_model"].predict(X_sim))
    sy10 = np.maximum(0.0, bundle["specific_yield_p10"].predict(X_sim))
    sy90 = np.maximum(0.0, bundle["specific_yield_p90"].predict(X_sim))
    sc = np.clip(bundle["self_consumption_ratio_model"].predict(X_sim), 0.0, 1.0)

    gen50 = sy50 * cap_arr
    gen10 = np.minimum(sy10 * cap_arr, gen50)
    gen90 = np.maximum(sy90 * cap_arr, gen50)

    n_months = len(bill_months)
    out: dict[float, dict[str, np.ndarray]] = {}
    for i, cap in enumerate(capacities_kw):
        sl = slice(i * n_months, (i + 1) * n_months)
        out[float(cap)] = {
            "p50": gen50[sl],
            "p10": gen10[sl],
            "p90": gen90[sl],
            "self_consumption_ratio": sc[sl],
        }

    drivers: list[dict[str, Any]] = []
    drivers_target = None
    if explain_capacity_kw is not None and float(explain_capacity_kw) in out:
        idx = capacities_kw.index(explain_capacity_kw) * n_months
        # Explain the highest-generation month so the drivers reflect a typical sunny month
        row = X_sim.iloc[[idx + int(np.argmax(out[float(explain_capacity_kw)]["p50"]))]]
        drivers = explain_single_prediction(bundle["specific_yield_model"], row, top_k=top_k_drivers)
        drivers_target = "specific_yield"
        if not drivers:
            # Generation came from the location x month lookup; explain the self-consumption model instead
            drivers = explain_single_prediction(bundle["self_consumption_ratio_model"], row, top_k=top_k_drivers)
            drivers_target = "self_consumption_ratio" if drivers else None

    return {
        "by_capacity": out,
        "drivers": drivers,
        "drivers_target": drivers_target,
        "data_source": bundle.get("data_source", "unknown"),
        "model_names": {
            "specific_yield": getattr(bundle["specific_yield_model"], "model_name", "unknown"),
            "self_consumption_ratio": getattr(bundle["self_consumption_ratio_model"], "model_name", "unknown"),
        },
    }
