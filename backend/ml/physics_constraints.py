from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from eda.physics import verify_physical_relationships


@dataclass(frozen=True)
class ConservationAssessment:
    evaluated: bool
    justified: bool
    within_1kwh_pct: float
    export_gt_gen_rate: float
    import_gt_cons_rate: float
    reason: str


def assess_conservation_identity(
    train_df: pd.DataFrame,
    mapping: dict[str, str],
    min_adherence_pct: float = 95.0,
    max_bound_violation_rate: float = 0.02,
) -> ConservationAssessment:
    """Empirically check on training data whether conservation reconciliation is justified."""
    res: dict[str, Any] = verify_physical_relationships(train_df, mapping, rounding_tolerance_kwh=1.0)
    if not res.get("evaluated"):
        return ConservationAssessment(
            evaluated=False,
            justified=False,
            within_1kwh_pct=0.0,
            export_gt_gen_rate=1.0,
            import_gt_cons_rate=1.0,
            reason=str(res.get("reason", "Physical verification not evaluated.")),
        )

    n = max(int(res["rows_evaluated"]), 1)
    within_pct = float(res["within_1_0_kwh_pct"])
    bnds = res["self_consumption_bounds"]
    exp_rate = float(bnds["export_exceeds_generation_count"]) / n
    imp_rate = float(bnds["import_exceeds_gross_consumption_count"]) / n

    justified = (
        within_pct >= min_adherence_pct
        and exp_rate <= max_bound_violation_rate
        and imp_rate <= max_bound_violation_rate
    )
    reason = (
        f"Within 1 kWh adherence={within_pct:.2f}% (threshold {min_adherence_pct}%), "
        f"export>gen rate={exp_rate:.4f}, import>cons rate={imp_rate:.4f}."
    )
    return ConservationAssessment(
        evaluated=True,
        justified=justified,
        within_1kwh_pct=within_pct,
        export_gt_gen_rate=exp_rate,
        import_gt_cons_rate=imp_rate,
        reason=reason,
    )


def reconcile_audit_predictions(
    pred_generation: np.ndarray,
    pred_gross_consumption: np.ndarray,
    import_units: np.ndarray,
    export_units: np.ndarray,
    installed_capacity: np.ndarray | None = None,
    enforce_conservation: bool = True,
    max_monthly_yield_per_kwp: float = 220.0,
) -> dict[str, np.ndarray]:
    """Apply physical bounds and optional least-squares conservation projection for Audit Mode."""
    gen = np.maximum(0.0, np.asarray(pred_generation, dtype=float))
    cons = np.maximum(0.0, np.asarray(pred_gross_consumption, dtype=float))
    imp = np.maximum(0.0, np.asarray(import_units, dtype=float))
    exp = np.maximum(0.0, np.asarray(export_units, dtype=float))

    if installed_capacity is not None:
        cap = np.maximum(0.0, np.asarray(installed_capacity, dtype=float))
        max_gen = np.where(cap > 0, cap * max_monthly_yield_per_kwp, np.inf)
    else:
        max_gen = np.full_like(gen, np.inf)

    if enforce_conservation:
        # Orthogonal projection onto G - C = E - I with non-negative self-consumption S >= 0
        s_from_gen = gen - exp
        s_from_cons = cons - imp
        s_opt = 0.5 * (s_from_gen + s_from_cons)
        upper_s = np.maximum(0.0, max_gen - exp)
        self_cons = np.clip(s_opt, 0.0, upper_s)
        rec_gen = self_cons + exp
        rec_cons = self_cons + imp
    else:
        rec_gen = np.clip(gen, 0.0, max_gen)
        rec_cons = np.maximum(0.0, cons)
        self_cons = np.maximum(0.0, np.minimum(rec_gen - exp, rec_cons - imp))

    return {
        "solar_generation": rec_gen,
        "gross_consumption": rec_cons,
        "self_consumption": self_cons,
    }


def reconcile_simulation_predictions(
    pred_generation: np.ndarray,
    pred_gross_consumption: np.ndarray,
    pred_self_consumption_ratio: np.ndarray,
    installed_capacity: np.ndarray | None = None,
    max_monthly_yield_per_kwp: float = 220.0,
) -> dict[str, np.ndarray]:
    """Derive physically consistent solar generation, self-consumption, import, and export."""
    gen = np.maximum(0.0, np.asarray(pred_generation, dtype=float))
    if installed_capacity is not None:
        cap = np.maximum(0.0, np.asarray(installed_capacity, dtype=float))
        max_gen = np.where(cap > 0, cap * max_monthly_yield_per_kwp, np.inf)
        gen = np.minimum(gen, max_gen)

    gross_cons = np.maximum(0.0, np.asarray(pred_gross_consumption, dtype=float))
    ratio = np.clip(np.asarray(pred_self_consumption_ratio, dtype=float), 0.0, 1.0)

    self_cons = np.minimum(ratio * gen, np.minimum(gen, gross_cons))
    self_cons = np.maximum(0.0, self_cons)
    export_units = np.maximum(0.0, gen - self_cons)
    import_units = np.maximum(0.0, gross_cons - self_cons)

    return {
        "solar_generation": gen,
        "gross_consumption": gross_cons,
        "self_consumption": self_cons,
        "import_units": import_units,
        "export_units": export_units,
    }
