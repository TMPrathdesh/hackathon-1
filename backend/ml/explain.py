from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import shap

from ml.modeling import PreprocessedBundle


def _compute_tree_shap_matrix(
    bundle: PreprocessedBundle,
    x_mat: pd.DataFrame,
) -> tuple[np.ndarray | None, str]:
    """Compute TreeSHAP matrix via shap.TreeExplainer or LightGBM native pred_contrib.

    For an ensemble, the lead member (the best single model) is explained.
    """
    bundle = getattr(bundle, "primary", bundle)
    if getattr(bundle, "model_name", "") == "baseline":
        return None, "not_applicable_lookup_baseline"
    try:
        explainer = shap.TreeExplainer(bundle.estimator)
        shap_vals = np.asarray(explainer.shap_values(x_mat), dtype=float)
        if shap_vals.ndim == 3:
            shap_vals = shap_vals[0]
        return shap_vals, "shap.TreeExplainer"
    except (ValueError, RuntimeError, TypeError, AttributeError):
        if bundle.model_name.startswith("lightgbm") and hasattr(bundle.estimator, "predict"):
            contribs = np.asarray(bundle.estimator.predict(x_mat, pred_contrib=True), dtype=float)
            return contribs[:, :-1], "lightgbm.pred_contrib"
        return None, "unavailable"


def compute_global_importance_and_shap(
    bundle: PreprocessedBundle,
    X_eval: pd.DataFrame,
    max_samples: int = 400,
) -> dict[str, Any]:
    """Compute global model feature importances and TreeSHAP summary values."""
    x_mat = bundle.transform_X(X_eval)
    x_sample = x_mat.sample(max_samples, random_state=42) if len(x_mat) > max_samples else x_mat

    native_imp: dict[str, float] = {}
    if hasattr(bundle.estimator, "feature_importances_"):
        raw_imp = np.asarray(bundle.estimator.feature_importances_, dtype=float)
        total = float(raw_imp.sum()) or 1.0
        native_imp = {
            name: round(float(val / total), 5)
            for name, val in zip(bundle.feature_names, raw_imp)
        }
    elif hasattr(bundle.estimator, "get_feature_importance"):
        raw_imp = np.asarray(bundle.estimator.get_feature_importance(), dtype=float)
        total = float(raw_imp.sum()) or 1.0
        native_imp = {
            name: round(float(val / total), 5)
            for name, val in zip(bundle.feature_names, raw_imp)
        }

    shap_vals, shap_method = _compute_tree_shap_matrix(bundle, x_sample)
    mean_abs_shap: dict[str, float] = {}
    if shap_vals is not None:
        mean_abs = np.abs(shap_vals).mean(axis=0)
        mean_abs_shap = {
            name: round(float(val), 5)
            for name, val in sorted(
                zip(bundle.feature_names, mean_abs),
                key=lambda item: item[1],
                reverse=True,
            )
        }

    sorted_native = dict(sorted(native_imp.items(), key=lambda kv: kv[1], reverse=True))
    return {
        "shap_method": shap_method,
        "samples_explained": len(x_sample),
        "normalized_feature_importance": sorted_native,
        "mean_abs_shap": mean_abs_shap,
    }


def explain_single_prediction(
    bundle: PreprocessedBundle,
    X_row: pd.DataFrame,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """Return top_k local SHAP feature drivers for a single prediction row."""
    x_mat = bundle.transform_X(X_row.iloc[[0]])
    shap_vals, _ = _compute_tree_shap_matrix(bundle, x_mat)
    if shap_vals is None:
        return []

    row_shap = shap_vals[0]
    raw_row = X_row.iloc[0]
    drivers = [
        {
            "feature": name,
            "value": str(raw_row[name]) if name in raw_row else "",
            "shap_impact": round(float(sval), 4),
        }
        for name, sval in zip(bundle.feature_names, row_shap)
    ]
    drivers.sort(key=lambda d: abs(d["shap_impact"]), reverse=True)
    return drivers[:top_k]
