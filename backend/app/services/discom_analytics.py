from __future__ import annotations

import calendar
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from app.core.config import settings
from eda.loader import discover_dataset_files, load_raw_dataset, parse_bill_month_series
from eda.schema import resolve_schema
from ml.features import standardize_canonical_frame

SYNTHETIC_MANIFEST = "_SYNTHETIC_MANIFEST.json"
PEAK_OFFSET_FACTOR = 0.72  # assumed share of nameplate capacity delivered at the midday peak

# Clearly labelled illustrative summary used ONLY when no dataset (real or synthetic) is present
DEMO_DISCOM_OVERVIEW: dict[str, Any] = {
    "mode": "demo",
    "demo_notice": (
        "Illustrative sample numbers. No dataset found: put Dataset S5 in backend/data/raw/ "
        "or generate the synthetic dataset to see computed analytics."
    ),
    "data_notice": None,
    "summary": {
        "total_solar_consumers": 1100,
        "total_installed_capacity_kwp": 3740.0,
        "annual_solar_generation_mwh": 5310.8,
        "annual_grid_export_mwh": 2980.4,
        "export_share_pct": 56.1,
        "net_exporter_bill_share_pct": 41.0,
        "estimated_daytime_peak_offset_mw": 2.69,
        "avg_specific_yield_kwh_per_kwp_month": 118.3,
    },
    "by_division": [
        {"division": "Bhubaneswar", "consumers": 340, "capacity_kwp": 1210, "avg_yield_kwh_kwp": 121.4, "export_mwh": 980.2, "export_share_pct": 55.2},
        {"division": "Cuttack", "consumers": 215, "capacity_kwp": 710, "avg_yield_kwh_kwp": 118.9, "export_mwh": 555.0, "export_share_pct": 54.0},
        {"division": "Sambalpur", "consumers": 165, "capacity_kwp": 560, "avg_yield_kwh_kwp": 124.8, "export_mwh": 462.5, "export_share_pct": 57.1},
        {"division": "Berhampur", "consumers": 150, "capacity_kwp": 495, "avg_yield_kwh_kwp": 123.5, "export_mwh": 401.1, "export_share_pct": 56.6},
        {"division": "Balasore", "consumers": 120, "capacity_kwp": 385, "avg_yield_kwh_kwp": 115.2, "export_mwh": 295.4, "export_share_pct": 55.0},
        {"division": "Rourkela", "consumers": 110, "capacity_kwp": 380, "avg_yield_kwh_kwp": 121.8, "export_mwh": 286.2, "export_share_pct": 53.8},
    ],
    "monthly_grid_exchange": [
        {"month": "2025-10", "label": "Oct", "generation_mwh": 448, "export_mwh": 265, "import_mwh": 325, "self_consumption_mwh": 183},
        {"month": "2025-11", "label": "Nov", "generation_mwh": 446, "export_mwh": 280, "import_mwh": 290, "self_consumption_mwh": 166},
        {"month": "2025-12", "label": "Dec", "generation_mwh": 440, "export_mwh": 285, "import_mwh": 285, "self_consumption_mwh": 155},
        {"month": "2026-01", "label": "Jan", "generation_mwh": 425, "export_mwh": 248, "import_mwh": 310, "self_consumption_mwh": 177},
        {"month": "2026-02", "label": "Feb", "generation_mwh": 442, "export_mwh": 260, "import_mwh": 295, "self_consumption_mwh": 182},
        {"month": "2026-03", "label": "Mar", "generation_mwh": 528, "export_mwh": 305, "import_mwh": 360, "self_consumption_mwh": 223},
        {"month": "2026-04", "label": "Apr", "generation_mwh": 546, "export_mwh": 290, "import_mwh": 445, "self_consumption_mwh": 256},
        {"month": "2026-05", "label": "May", "generation_mwh": 555, "export_mwh": 282, "import_mwh": 490, "self_consumption_mwh": 273},
        {"month": "2026-06", "label": "Jun", "generation_mwh": 398, "export_mwh": 205, "import_mwh": 415, "self_consumption_mwh": 193},
        {"month": "2026-07", "label": "Jul", "generation_mwh": 340, "export_mwh": 172, "import_mwh": 385, "self_consumption_mwh": 168},
        {"month": "2026-08", "label": "Aug", "generation_mwh": 352, "export_mwh": 180, "import_mwh": 390, "self_consumption_mwh": 172},
        {"month": "2026-09", "label": "Sep", "generation_mwh": 390, "export_mwh": 208, "import_mwh": 365, "self_consumption_mwh": 182},
    ],
    "capacity_distribution": [
        {"bucket": "1 kW", "consumers": 280},
        {"bucket": "2 kW", "consumers": 360},
        {"bucket": "3 kW", "consumers": 310},
        {"bucket": "4-5 kW", "consumers": 110},
        {"bucket": ">5 kW", "consumers": 40},
    ],
}


def _resolve_source() -> tuple[str, Path | None]:
    raw = settings.resolve_path(settings.raw_data_dir)
    if discover_dataset_files(raw):
        return "live_dataset", raw
    synth = settings.resolve_path(settings.synthetic_data_dir)
    if (synth / SYNTHETIC_MANIFEST).exists() and discover_dataset_files(synth):
        return "synthetic_dataset", synth
    return "demo", None


def _dir_fingerprint(directory: Path) -> tuple[tuple[str, int], ...]:
    return tuple((str(p), p.stat().st_mtime_ns) for p in discover_dataset_files(directory))


def _capacity_bucket(cap: float) -> str:
    if cap <= 1.25:
        return "1 kW"
    if cap <= 2.25:
        return "2 kW"
    if cap <= 3.25:
        return "3 kW"
    if cap <= 5.25:
        return "4-5 kW"
    return ">5 kW"


def _aggregate(df: pd.DataFrame) -> dict[str, Any] | None:
    schema = resolve_schema([str(c) for c in df.columns])
    m = schema.mapping
    if "installed_capacity" not in m or "solar_generation" not in m:
        return None
    canon = standardize_canonical_frame(df, m)

    work = pd.DataFrame(index=canon.index)
    work["consumer_id"] = canon["consumer_id"].astype(str) if "consumer_id" in canon else canon.index.astype(str)
    if "location" in canon:
        loc = canon["location"].astype("string").str.strip()
        loc = loc.mask(loc.isna() | loc.str.lower().isin(["", "none", "nan", "null"]), "Not recorded")
        work["location"] = loc.str.title().replace({"Not Recorded": "Not recorded"}).astype(str)
    else:
        work["location"] = "Odisha"
    work["month"] = parse_bill_month_series(canon["bill_month"]) if "bill_month" in canon else "All"
    work["cap"] = pd.to_numeric(canon["installed_capacity"], errors="coerce").fillna(0.0)
    work["gen"] = pd.to_numeric(canon["solar_generation"], errors="coerce")
    work["exp"] = pd.to_numeric(canon.get("export_units", np.nan), errors="coerce")
    work["imp"] = pd.to_numeric(canon.get("import_units", np.nan), errors="coerce")
    work = work[work["gen"].notna()].copy()
    if work.empty:
        return None
    work["exp"] = work["exp"].fillna(0.0).clip(lower=0.0)
    work["imp"] = work["imp"].fillna(0.0).clip(lower=0.0)
    work["self"] = (work["gen"] - work["exp"]).clip(lower=0.0)

    # One capacity per consumer (median of their bills), then sum: fixes the old mean x unique-count bug
    consumer_cap = work.groupby("consumer_id")["cap"].median()
    consumer_loc = work.groupby("consumer_id")["location"].agg(lambda s: s.mode().iat[0])
    total_cap = float(consumer_cap.sum())

    by_loc_rows = []
    for loc, grp in work.groupby("location", dropna=False):
        ids = grp["consumer_id"].unique()
        cap_kwp = float(consumer_cap.loc[ids].sum())
        cap_months = float(grp["cap"].sum())
        gen_sum = float(grp["gen"].sum())
        exp_sum = float(grp["exp"].sum())
        by_loc_rows.append(
            {
                "division": str(loc),
                "consumers": len(ids),
                "capacity_kwp": round(cap_kwp, 1),
                "avg_yield_kwh_kwp": round(gen_sum / cap_months, 1) if cap_months > 0 else 0.0,
                "export_mwh": round(exp_sum / 1000.0, 2),
                "export_share_pct": round(100.0 * exp_sum / gen_sum, 1) if gen_sum > 0 else 0.0,
            }
        )
    by_loc_rows.sort(key=lambda r: r["consumers"], reverse=True)

    monthly = (
        work.groupby("month", dropna=True)
        .agg(gen=("gen", "sum"), exp=("exp", "sum"), imp=("imp", "sum"), selfc=("self", "sum"))
        .reset_index()
        .sort_values("month")
    )
    monthly_rows = []
    for r in monthly.itertuples(index=False):
        label = str(r.month)
        try:
            label = calendar.month_abbr[int(str(r.month)[5:7])]
        except (ValueError, IndexError):
            pass
        monthly_rows.append(
            {
                "month": str(r.month),
                "label": label,
                "generation_mwh": round(float(r.gen) / 1000.0, 2),
                "export_mwh": round(float(r.exp) / 1000.0, 2),
                "import_mwh": round(float(r.imp) / 1000.0, 2),
                "self_consumption_mwh": round(float(r.selfc) / 1000.0, 2),
            }
        )

    buckets = consumer_cap.map(_capacity_bucket).value_counts()
    order = ["1 kW", "2 kW", "3 kW", "4-5 kW", ">5 kW"]
    gen_total = float(work["gen"].sum())
    exp_total = float(work["exp"].sum())
    cap_month_total = float(work["cap"].sum())
    return {
        "summary": {
            "total_solar_consumers": int(consumer_cap.shape[0]),
            "total_installed_capacity_kwp": round(total_cap, 1),
            "annual_solar_generation_mwh": round(gen_total / 1000.0, 2),
            "annual_grid_export_mwh": round(exp_total / 1000.0, 2),
            "export_share_pct": round(100.0 * exp_total / gen_total, 1) if gen_total > 0 else 0.0,
            "net_exporter_bill_share_pct": round(100.0 * float((work["exp"] >= work["imp"]).mean()), 1),
            "estimated_daytime_peak_offset_mw": round(total_cap * PEAK_OFFSET_FACTOR / 1000.0, 2),
            "avg_specific_yield_kwh_per_kwp_month": round(gen_total / cap_month_total, 1) if cap_month_total > 0 else 0.0,
        },
        "by_division": by_loc_rows[:12],
        "monthly_grid_exchange": monthly_rows,
        "capacity_distribution": [{"bucket": b, "consumers": int(buckets.get(b, 0))} for b in order],
        "consumers_by_location": consumer_loc.value_counts().to_dict(),
    }


@lru_cache(maxsize=4)
def _cached_overview(directory_str: str, fingerprint: tuple[tuple[str, int], ...]) -> dict[str, Any] | None:
    # Hidden-test rows carry no targets and must never feed analytics
    loaded = load_raw_dataset(Path(directory_str), include_test_split=False)
    return _aggregate(loaded.df)


def get_discom_overview(raw_dir: Path | None = None) -> dict[str, Any]:
    """DISCOM rooftop solar planning metrics from real data, labelled synthetic data, or a demo."""
    if raw_dir is not None:
        mode, directory = ("live_dataset", raw_dir) if discover_dataset_files(raw_dir) else ("demo", None)
    else:
        mode, directory = _resolve_source()
    if directory is None:
        return DEMO_DISCOM_OVERVIEW

    cached = _cached_overview(str(directory), _dir_fingerprint(directory))
    if cached is None:
        return DEMO_DISCOM_OVERVIEW
    agg = dict(cached)

    manifest = {}
    if mode == "synthetic_dataset":
        try:
            manifest = json.loads((directory / SYNTHETIC_MANIFEST).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            manifest = {}
    agg.pop("consumers_by_location", None)
    return {
        "mode": mode,
        "demo_notice": None,
        "data_notice": (
            "Computed from a generated dataset with the same columns as Dataset S5 "
            f"({manifest.get('consumers', '?'):,} simulated consumers). These are not real Odisha consumers."
            if mode == "synthetic_dataset"
            else "Computed from the portal dataset (train and validation splits only; hidden test rows excluded)."
        ),
        **agg,
    }
