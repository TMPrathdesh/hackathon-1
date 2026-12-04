from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from app.core.config import settings
from eda.loader import discover_dataset_files, load_raw_dataset
from eda.schema import resolve_schema

# Clearly labeled illustrative demo summary used ONLY when portal dataset is absent
DEMO_DISCOM_OVERVIEW: dict[str, Any] = {
    "mode": "demo",
    "demo_notice": (
        "Illustrative sample DISCOM planning metrics shown in Demo Mode because "
        "rooftop_solar_monthly has not been placed in backend/data/raw/ yet."
    ),
    "summary": {
        "total_solar_consumers": 1100,
        "total_installed_capacity_kwp": 3740.0,
        "annual_solar_generation_mwh": 5310.8,
        "annual_grid_export_mwh": 2980.4,
        "estimated_daytime_peak_offset_mw": 2.65,
    },
    "by_division": [
        {"division": "Bhubaneswar (TPCODL)", "consumers": 340, "capacity_kwp": 1210, "avg_yield_kwh_kwp": 121.4, "export_mwh": 980.2},
        {"division": "Cuttack (TPCODL)", "consumers": 215, "capacity_kwp": 710, "avg_yield_kwh_kwp": 118.9, "export_mwh": 555.0},
        {"division": "Sambalpur (TPWODL)", "consumers": 165, "capacity_kwp": 560, "avg_yield_kwh_kwp": 124.8, "export_mwh": 462.5},
        {"division": "Berhampur (TPSODL)", "consumers": 150, "capacity_kwp": 495, "avg_yield_kwh_kwp": 123.5, "export_mwh": 401.1},
        {"division": "Balasore (TPNODL)", "consumers": 120, "capacity_kwp": 385, "avg_yield_kwh_kwp": 115.2, "export_mwh": 295.4},
        {"division": "Rourkela (TPWODL)", "consumers": 110, "capacity_kwp": 380, "avg_yield_kwh_kwp": 121.8, "export_mwh": 286.2},
    ],
    "monthly_grid_exchange": [
        {"month": "Jan", "generation_mwh": 425, "export_mwh": 248, "import_mwh": 310},
        {"month": "Feb", "generation_mwh": 442, "export_mwh": 260, "import_mwh": 295},
        {"month": "Mar", "generation_mwh": 528, "export_mwh": 305, "import_mwh": 360},
        {"month": "Apr", "generation_mwh": 546, "export_mwh": 290, "import_mwh": 445},
        {"month": "May", "generation_mwh": 555, "export_mwh": 282, "import_mwh": 490},
        {"month": "Jun", "generation_mwh": 398, "export_mwh": 205, "import_mwh": 415},
        {"month": "Jul", "generation_mwh": 340, "export_mwh": 172, "import_mwh": 385},
        {"month": "Aug", "generation_mwh": 352, "export_mwh": 180, "import_mwh": 390},
        {"month": "Sep", "generation_mwh": 390, "export_mwh": 208, "import_mwh": 365},
        {"month": "Oct", "generation_mwh": 448, "export_mwh": 265, "import_mwh": 325},
        {"month": "Nov", "generation_mwh": 446, "export_mwh": 280, "import_mwh": 290},
        {"month": "Dec", "generation_mwh": 440, "export_mwh": 285, "import_mwh": 285},
    ],
}


def get_discom_overview(raw_dir: Path | None = None) -> dict[str, Any]:
    """Return aggregated DISCOM rooftop solar planning metrics (live dataset or labeled demo)."""
    resolved_raw = raw_dir or settings.resolve_path(settings.raw_data_dir)
    files = discover_dataset_files(resolved_raw)
    if not files:
        return DEMO_DISCOM_OVERVIEW

    loaded = load_raw_dataset(resolved_raw)
    df = loaded.df
    schema = resolve_schema([str(c) for c in df.columns])
    m = schema.mapping

    if "installed_capacity" not in m or "solar_generation" not in m:
        return DEMO_DISCOM_OVERVIEW

    work = pd.DataFrame(index=df.index)
    work["consumer_id"] = df[m["consumer_id"]] if "consumer_id" in m else df.index
    work["location"] = df[m["location"]].astype(str) if "location" in m else "Odisha"
    work["bill_month"] = df[m["bill_month"]].astype(str) if "bill_month" in m else "All"
    work["cap"] = pd.to_numeric(df[m["installed_capacity"]], errors="coerce").fillna(0.0)
    work["gen"] = pd.to_numeric(df[m["solar_generation"]], errors="coerce").fillna(0.0)
    work["exp"] = pd.to_numeric(df[m["export_units"]], errors="coerce").fillna(0.0) if "export_units" in m else 0.0
    work["imp"] = pd.to_numeric(df[m["import_units"]], errors="coerce").fillna(0.0) if "import_units" in m else 0.0

    per_consumer_cap = work.groupby("consumer_id")["cap"].median().sum()
    by_loc = (
        work.groupby("location", dropna=False)
        .agg(
            consumers=("consumer_id", "nunique"),
            capacity_kwp=("cap", lambda s: round(float(s.mean() * len(s.unique())), 1)),
            gen_sum=("gen", "sum"),
            cap_sum=("cap", "sum"),
            export_mwh=("exp", lambda s: round(float(s.sum() / 1000.0), 2)),
        )
        .reset_index()
    )
    by_loc["avg_yield_kwh_kwp"] = by_loc.apply(
        lambda r: round(float(r["gen_sum"] / r["cap_sum"]), 2) if r["cap_sum"] > 0 else 0.0, axis=1
    )
    by_loc = by_loc.sort_values("consumers", ascending=False).head(10)

    monthly = (
        work.groupby("bill_month", dropna=False)
        .agg(
            generation_mwh=("gen", lambda s: round(float(s.sum() / 1000.0), 2)),
            export_mwh=("exp", lambda s: round(float(s.sum() / 1000.0), 2)),
            import_mwh=("imp", lambda s: round(float(s.sum() / 1000.0), 2)),
        )
        .reset_index()
        .rename(columns={"bill_month": "month"})
        .sort_values("month")
    )

    return {
        "mode": "live_dataset",
        "demo_notice": None,
        "summary": {
            "total_solar_consumers": int(work["consumer_id"].nunique()),
            "total_installed_capacity_kwp": round(float(per_consumer_cap), 1),
            "annual_solar_generation_mwh": round(float(work["gen"].sum() / 1000.0), 2),
            "annual_grid_export_mwh": round(float(work["exp"].sum() / 1000.0), 2),
            "estimated_daytime_peak_offset_mw": round(float(per_consumer_cap * 0.72 / 1000.0), 2),
        },
        "by_division": [
            {
                "division": str(r["location"]),
                "consumers": int(r["consumers"]),
                "capacity_kwp": float(r["capacity_kwp"]),
                "avg_yield_kwh_kwp": float(r["avg_yield_kwh_kwp"]),
                "export_mwh": float(r["export_mwh"]),
            }
            for _, r in by_loc.iterrows()
        ],
        "monthly_grid_exchange": monthly.to_dict(orient="records"),
    }
