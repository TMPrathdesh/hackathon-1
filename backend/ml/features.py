from __future__ import annotations

import calendar
import re
from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.services.config_loader import load_assumptions_config, physics_prior_kwh_per_kwp
from eda.loader import parse_bill_month_series

FORBIDDEN_TARGET_COLUMNS: frozenset[str] = frozenset(
    {
        "solar_generation",
        "gross_consumption",
        "specific_yield",
        "self_consumption",
        "self_consumption_ratio",
    }
)

CATEGORICAL_COLUMNS: tuple[str, ...] = ("location", "tariff", "phase", "season")

AUDIT_NUMERIC_COLUMNS: tuple[str, ...] = (
    "installed_capacity",
    "sanctioned_load",
    "import_units",
    "export_units",
    "month_num",
    "month_sin",
    "month_cos",
    "days_in_month",
    "capacity_to_load_ratio",
    "capacity_x_days",
    "net_export",
    "total_grid_exchange",
    "export_per_kwp",
    "import_per_load",
    "export_to_import_ratio",
    "prior_kwh_per_kwp",
    "prior_generation_kwh",
    "export_to_prior_ratio",
)

SIMULATION_NUMERIC_COLUMNS: tuple[str, ...] = (
    "installed_capacity",
    "sanctioned_load",
    "pre_solar_monthly_kwh",
    "month_num",
    "month_sin",
    "month_cos",
    "days_in_month",
    "capacity_to_load_ratio",
    "capacity_x_days",
    "demand_to_capacity_ratio",
    "demand_per_load",
    "prior_kwh_per_kwp",
    "prior_generation_kwh",
    "demand_to_prior_generation_ratio",
)

# Above this median value the "installed_capacity" column is almost certainly in watts, not kWp.
CAPACITY_WATTS_THRESHOLD = 100.0


@dataclass(frozen=True)
class FeatureSpec:
    mode: str
    numeric_cols: list[str]
    categorical_cols: list[str]
    all_cols: list[str]


def normalize_category_value(value: object) -> str:
    """Lower-case, trim and collapse whitespace so 'Bhubaneswar ' == 'bhubaneswar'."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "unknown"
    text = " ".join(str(value).strip().lower().split())
    return text or "unknown"


def normalize_category_series(series: pd.Series) -> pd.Series:
    return series.astype("string").fillna("unknown").map(normalize_category_value).astype("string")


_DOMESTIC_HINTS = ("dom", "resid", "house", "kutir")
_COMMERCIAL_HINTS = ("general", "gp", "comm", "non dom", "non-dom", "nondom", "business")


def align_to_known_category(value: str, known: list[str] | None) -> str:
    """Map a user-facing label onto the category spelling the model was trained on.

    Order: exact match, substring match either way, then domestic/commercial keyword family.
    Anything still unmatched is returned normalised and is treated as an unseen category.
    """
    norm = normalize_category_value(value)
    if not known:
        return norm
    known_norm = [normalize_category_value(k) for k in known]
    if norm in known_norm:
        return norm
    for k in known_norm:
        if k and (k in norm or norm in k):
            return k
    tokens = re.sub(r"[_\-]", " ", norm)
    for hints in (_DOMESTIC_HINTS, _COMMERCIAL_HINTS):
        if any(h in tokens for h in hints):
            for k in known_norm:
                if any(h in k for h in hints):
                    return k
    return norm


def _month_to_season(month_num: int) -> str:
    if month_num in (3, 4, 5):
        return "summer"
    if month_num in (6, 7, 8, 9):
        return "monsoon"
    if month_num in (10, 11):
        return "postmonsoon"
    if month_num in (12, 1, 2):
        return "winter"
    return "unknown"


def _extract_calendar(series: pd.Series) -> pd.DataFrame:
    ym = parse_bill_month_series(series)
    dt = pd.to_datetime(ym + "-01", format="%Y-%m-%d", errors="coerce")
    month_num = dt.dt.month.fillna(6).astype(int)
    year_num = dt.dt.year.fillna(2026).astype(int)
    days = [calendar.monthrange(int(y), int(m))[1] for y, m in zip(year_num, month_num)]
    angles = 2.0 * np.pi * (month_num - 1) / 12.0
    return pd.DataFrame(
        {
            "month_num": month_num.astype(float),
            "month_sin": np.sin(angles),
            "month_cos": np.cos(angles),
            "days_in_month": np.asarray(days, dtype=float),
            "season": [_month_to_season(int(m)) for m in month_num],
        },
        index=series.index,
    )


def _default_calendar(index: pd.Index) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "month_num": 6.0,
            "month_sin": 0.0,
            "month_cos": -1.0,
            "days_in_month": 30.0,
            "season": "monsoon",
        },
        index=index,
    )


def _physics_prior(location: pd.Series, month_num: pd.Series) -> pd.Series:
    """Expected kWh per kWp for each row's location and month (PVGIS if fetched, else baseline)."""
    assumptions = load_assumptions_config()
    pairs = pd.DataFrame({"loc": location.astype(str), "m": month_num.astype(int)})
    cache: dict[tuple[str, int], float] = {}
    for loc, m in pairs.drop_duplicates().itertuples(index=False, name=None):
        cache[(loc, m)] = physics_prior_kwh_per_kwp(loc, m, assumptions)
    return pd.Series(
        [cache[(loc, m)] for loc, m in pairs.itertuples(index=False, name=None)],
        index=location.index,
        dtype=float,
    )


def standardize_canonical_frame(df: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    """Create a canonical DataFrame keyed by standard Problem 5 column names.

    Also converts installed_capacity from watts to kWp when the column is clearly in watts
    (Data Guide p. 10 marks the unit as unconfirmed).
    """
    out = pd.DataFrame(index=df.index)
    for canon, raw_col in mapping.items():
        if raw_col in df.columns:
            out[canon] = df[raw_col]
    if "installed_capacity" in out.columns:
        cap = pd.to_numeric(out["installed_capacity"], errors="coerce")
        if cap.notna().any() and float(cap.median()) > CAPACITY_WATTS_THRESHOLD:
            out["installed_capacity"] = cap / 1000.0
            out.attrs["capacity_unit_converted_from_watts"] = True
    return out


def _common_categoricals(canon_df: pd.DataFrame, feat: pd.DataFrame, cal: pd.DataFrame) -> None:
    for cat in ("location", "tariff", "phase"):
        if cat in canon_df:
            feat[cat] = normalize_category_series(canon_df[cat])
        else:
            feat[cat] = "unknown"
    feat["season"] = cal["season"].astype("string")


def build_audit_features(canon_df: pd.DataFrame) -> tuple[pd.DataFrame, FeatureSpec]:
    """Pipeline A feature builder: uses hidden-test available inputs (including import/export)."""
    feat = pd.DataFrame(index=canon_df.index)
    cal = _extract_calendar(canon_df["bill_month"]) if "bill_month" in canon_df else _default_calendar(canon_df.index)

    for col in ("month_num", "month_sin", "month_cos", "days_in_month"):
        feat[col] = cal[col]

    cap = pd.to_numeric(canon_df.get("installed_capacity", 0.0), errors="coerce").fillna(0.0)
    load = pd.to_numeric(canon_df.get("sanctioned_load", 0.0), errors="coerce").fillna(0.0)
    imp = pd.to_numeric(canon_df.get("import_units", 0.0), errors="coerce").fillna(0.0)
    exp = pd.to_numeric(canon_df.get("export_units", 0.0), errors="coerce").fillna(0.0)

    _common_categoricals(canon_df, feat, cal)
    prior = _physics_prior(feat["location"], feat["month_num"])

    feat["installed_capacity"] = cap
    feat["sanctioned_load"] = load
    feat["import_units"] = imp
    feat["export_units"] = exp
    feat["capacity_to_load_ratio"] = np.where(load > 0, cap / load, 0.0)
    feat["capacity_x_days"] = cap * feat["days_in_month"]
    feat["net_export"] = exp - imp
    feat["total_grid_exchange"] = exp + imp
    feat["export_per_kwp"] = np.where(cap > 0, exp / cap, 0.0)
    feat["import_per_load"] = np.where(load > 0, imp / load, 0.0)
    feat["export_to_import_ratio"] = exp / (np.maximum(imp, 0.0) + 1.0)
    feat["prior_kwh_per_kwp"] = prior
    feat["prior_generation_kwh"] = prior * cap
    feat["export_to_prior_ratio"] = np.where(prior * cap > 0, exp / np.maximum(prior * cap, 1e-6), 0.0)

    assert FORBIDDEN_TARGET_COLUMNS.isdisjoint(feat.columns), "Target leakage detected in audit features!"
    num_cols = list(AUDIT_NUMERIC_COLUMNS)
    cat_cols = list(CATEGORICAL_COLUMNS)
    return feat[num_cols + cat_cols], FeatureSpec(
        mode="audit",
        numeric_cols=num_cols,
        categorical_cols=cat_cols,
        all_cols=num_cols + cat_cols,
    )


def build_simulation_features(
    canon_df: pd.DataFrame,
    pre_solar_col: str = "pre_solar_monthly_kwh",
) -> tuple[pd.DataFrame, FeatureSpec]:
    """Pipeline B feature builder: prospective simulation with NO post-solar import/export."""
    feat = pd.DataFrame(index=canon_df.index)
    cal = _extract_calendar(canon_df["bill_month"]) if "bill_month" in canon_df else _default_calendar(canon_df.index)

    for col in ("month_num", "month_sin", "month_cos", "days_in_month"):
        feat[col] = cal[col]

    cap = pd.to_numeric(canon_df.get("installed_capacity", 0.0), errors="coerce").fillna(0.0)
    load = pd.to_numeric(canon_df.get("sanctioned_load", 0.0), errors="coerce").fillna(0.0)

    if pre_solar_col in canon_df:
        pre_solar = pd.to_numeric(canon_df[pre_solar_col], errors="coerce").fillna(0.0)
    elif "gross_consumption" in canon_df:
        # During training, the household's underlying demand proxies pre-solar consumption
        pre_solar = pd.to_numeric(canon_df["gross_consumption"], errors="coerce").fillna(0.0)
    else:
        pre_solar = pd.Series(0.0, index=canon_df.index)

    _common_categoricals(canon_df, feat, cal)
    prior = _physics_prior(feat["location"], feat["month_num"])
    prior_gen = prior * cap

    feat["installed_capacity"] = cap
    feat["sanctioned_load"] = load
    feat["pre_solar_monthly_kwh"] = pre_solar
    feat["capacity_to_load_ratio"] = np.where(load > 0, cap / load, 0.0)
    feat["capacity_x_days"] = cap * feat["days_in_month"]
    feat["demand_to_capacity_ratio"] = np.where(cap > 0, pre_solar / cap, 0.0)
    feat["demand_per_load"] = np.where(load > 0, pre_solar / load, 0.0)
    feat["prior_kwh_per_kwp"] = prior
    feat["prior_generation_kwh"] = prior_gen
    feat["demand_to_prior_generation_ratio"] = np.where(prior_gen > 0, pre_solar / np.maximum(prior_gen, 1e-6), 0.0)

    forbidden_sim = FORBIDDEN_TARGET_COLUMNS | {"import_units", "export_units"}
    assert forbidden_sim.isdisjoint(feat.columns), "Post-solar leakage detected in simulation features!"

    num_cols = list(SIMULATION_NUMERIC_COLUMNS)
    cat_cols = list(CATEGORICAL_COLUMNS)
    return feat[num_cols + cat_cols], FeatureSpec(
        mode="simulation",
        numeric_cols=num_cols,
        categorical_cols=cat_cols,
        all_cols=num_cols + cat_cols,
    )
