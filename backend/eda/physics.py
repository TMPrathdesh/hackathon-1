from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def verify_physical_relationships(
    df: pd.DataFrame,
    mapping: dict[str, str],
    rounding_tolerance_kwh: float = 1.0,
) -> dict[str, Any]:
    """Verify solar/consumption conservation laws strictly from actual records."""
    required = ("solar_generation", "gross_consumption", "import_units", "export_units")
    missing_cols = [c for c in required if c not in mapping]
    if missing_cols:
        return {
            "evaluated": False,
            "reason": f"Missing required columns for physical check: {missing_cols}",
        }

    gen = pd.to_numeric(df[mapping["solar_generation"]], errors="coerce")
    cons = pd.to_numeric(df[mapping["gross_consumption"]], errors="coerce")
    imp = pd.to_numeric(df[mapping["import_units"]], errors="coerce")
    exp = pd.to_numeric(df[mapping["export_units"]], errors="coerce")

    valid_mask = gen.notna() & cons.notna() & imp.notna() & exp.notna()
    n_valid = int(valid_mask.sum())
    if n_valid == 0:
        return {
            "evaluated": False,
            "reason": "No rows have all four non-null numeric fields (generation, consumption, import, export).",
        }

    gen_v = gen[valid_mask]
    cons_v = cons[valid_mask]
    imp_v = imp[valid_mask]
    exp_v = exp[valid_mask]

    # Identity 1: Gross consumption = Self-consumed solar + Import units -> Self_cons_from_cons = Gross - Import
    self_from_cons = cons_v - imp_v
    # Identity 2: Solar generation = Self-consumed solar + Export units -> Self_cons_from_gen = Solar_gen - Export
    self_from_gen = gen_v - exp_v
    # Combined identity: (Solar_gen - Gross_cons) - (Export - Import) == 0
    lhs = gen_v - cons_v
    rhs = exp_v - imp_v
    residual = lhs - rhs
    abs_res = residual.abs()
    denom = np.maximum.reduce([gen_v.abs().to_numpy(), cons_v.abs().to_numpy(), np.ones(n_valid)])
    rel_res = abs_res.to_numpy() / denom

    exact_match = int((abs_res <= 1e-6).sum())
    within_half_kwh = int((abs_res <= 0.5).sum())
    within_tol_kwh = int((abs_res <= rounding_tolerance_kwh).sum())
    moderate_diff = int(((abs_res > rounding_tolerance_kwh) & (abs_res <= 10.0)).sum())
    large_diff = int((abs_res > 10.0).sum())

    neg_self_from_cons = int((self_from_cons < -1e-6).sum())
    neg_self_from_gen = int((self_from_gen < -1e-6).sum())
    export_gt_gen = int((exp_v - gen_v > 1e-6).sum())
    import_gt_cons = int((imp_v - cons_v > 1e-6).sum())

    work = pd.DataFrame(
        {
            "lhs": lhs,
            "rhs": rhs,
            "residual": residual,
            "abs_residual": abs_res,
            "rel_residual": rel_res,
            "self_from_cons": self_from_cons,
            "self_from_gen": self_from_gen,
        },
        index=df.index[valid_mask],
    )

    group_breakdowns: dict[str, list[dict[str, Any]]] = {}
    for group_key in ("tariff", "location", "phase"):
        if group_key in mapping:
            g_series = df.loc[valid_mask, mapping[group_key]].astype("string").fillna("<MISSING>")
            grouped = (
                work.assign(_group=g_series)
                .groupby("_group", dropna=False)
                .agg(
                    rows=("abs_residual", "count"),
                    within_1kwh_pct=("abs_residual", lambda s: float((s <= rounding_tolerance_kwh).mean() * 100.0)),
                    median_abs_residual=("abs_residual", "median"),
                    p95_abs_residual=("abs_residual", lambda s: float(np.percentile(s, 95))),
                    max_abs_residual=("abs_residual", "max"),
                )
                .reset_index()
                .sort_values("rows", ascending=False)
                .head(20)
            )
            group_breakdowns[group_key] = grouped.rename(columns={"_group": group_key}).to_dict(orient="records")

    return {
        "evaluated": True,
        "rows_evaluated": n_valid,
        "rows_skipped_null": int(len(df) - n_valid),
        "rounding_tolerance_kwh": rounding_tolerance_kwh,
        "exact_match_count": exact_match,
        "exact_match_pct": round(exact_match / n_valid * 100.0, 4),
        "within_0_5_kwh_count": within_half_kwh,
        "within_0_5_kwh_pct": round(within_half_kwh / n_valid * 100.0, 4),
        "within_1_0_kwh_count": within_tol_kwh,
        "within_1_0_kwh_pct": round(within_tol_kwh / n_valid * 100.0, 4),
        "moderate_diff_1_to_10_kwh_count": moderate_diff,
        "large_diff_gt_10_kwh_count": large_diff,
        "residual_stats": {
            "mean": float(residual.mean()),
            "std": float(residual.std(ddof=1)) if n_valid > 1 else 0.0,
            "min": float(residual.min()),
            "p05": float(np.percentile(residual, 5)),
            "median": float(residual.median()),
            "p95": float(np.percentile(residual, 95)),
            "max": float(residual.max()),
            "mae": float(abs_res.mean()),
            "p95_abs": float(np.percentile(abs_res, 95)),
            "max_abs": float(abs_res.max()),
            "median_rel_error": float(np.median(rel_res)),
        },
        "self_consumption_bounds": {
            "negative_gross_minus_import_count": neg_self_from_cons,
            "negative_gen_minus_export_count": neg_self_from_gen,
            "export_exceeds_generation_count": export_gt_gen,
            "import_exceeds_gross_consumption_count": import_gt_cons,
        },
        "group_breakdowns": group_breakdowns,
        "sample_frame": work,
    }
