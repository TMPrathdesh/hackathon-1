from __future__ import annotations

import numpy as np
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error


def compute_regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """Compute MAE, RMSE, R2, and WAPE on finite pairs."""
    yt = np.asarray(y_true, dtype=float)
    yp = np.asarray(y_pred, dtype=float)
    mask = np.isfinite(yt) & np.isfinite(yp)
    if mask.sum() == 0:
        return {"mae": float("nan"), "rmse": float("nan"), "r2": float("nan"), "wape": float("nan")}

    yt_v = yt[mask]
    yp_v = yp[mask]
    mae = float(mean_absolute_error(yt_v, yp_v))
    rmse = float(root_mean_squared_error(yt_v, yp_v))
    r2 = float(r2_score(yt_v, yp_v)) if len(yt_v) >= 2 and np.std(yt_v) > 0 else float("nan")
    denom = float(np.abs(yt_v).sum())
    wape = float(np.abs(yt_v - yp_v).sum() / denom * 100.0) if denom > 0 else float("nan")

    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "r2": round(r2, 4) if np.isfinite(r2) else float("nan"),
        "wape": round(wape, 4) if np.isfinite(wape) else float("nan"),
    }
