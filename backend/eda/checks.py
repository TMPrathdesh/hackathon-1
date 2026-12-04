from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from eda.loader import parse_bill_month_series

NUMERIC_METRICS: tuple[str, ...] = (
    "solar_generation",
    "gross_consumption",
    "import_units",
    "export_units",
    "installed_capacity",
    "sanctioned_load",
)

CATEGORICAL_FIELDS: tuple[str, ...] = ("location", "tariff", "phase")


def _infer_semantic_type(series: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_numeric_dtype(series):
        return "numeric"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"
    return "categorical/string"


def _numeric_summary(series: pd.Series) -> dict[str, Any]:
    num = pd.to_numeric(series, errors="coerce").dropna()
    n = len(num)
    if n == 0:
        return {"count": 0, "missing": int(series.isna().sum())}
    return {
        "count": n,
        "missing": int(len(series) - n),
        "zeros": int((num == 0).sum()),
        "negatives": int((num < 0).sum()),
        "mean": float(num.mean()),
        "std": float(num.std(ddof=1)) if n > 1 else 0.0,
        "min": float(num.min()),
        "p01": float(np.percentile(num, 1)),
        "p05": float(np.percentile(num, 5)),
        "p25": float(np.percentile(num, 25)),
        "p50": float(np.percentile(num, 50)),
        "p75": float(np.percentile(num, 75)),
        "p95": float(np.percentile(num, 95)),
        "p99": float(np.percentile(num, 99)),
        "max": float(num.max()),
    }


def analyze_dimensions_and_schema(
    df: pd.DataFrame,
    source_files: list[str],
    total_size_bytes: int,
) -> dict[str, Any]:
    columns_info = []
    for col in df.columns:
        s = df[col]
        non_null = s.dropna()
        sample_vals = [str(v) for v in non_null.head(3).tolist()]
        columns_info.append(
            {
                "column": str(col),
                "dtype": str(s.dtype),
                "semantic_type": _infer_semantic_type(s),
                "non_null": int(s.notna().sum()),
                "missing": int(s.isna().sum()),
                "missing_pct": round(float(s.isna().mean() * 100.0), 3) if len(df) > 0 else 0.0,
                "n_unique": int(s.nunique(dropna=True)),
                "sample_values": sample_vals,
            }
        )

    return {
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "memory_mb": round(float(df.memory_usage(deep=True).sum() / (1024 * 1024)), 3),
        "disk_size_mb": round(float(total_size_bytes / (1024 * 1024)), 3),
        "source_files": source_files,
        "schema_table": columns_info,
    }


def analyze_missing_and_duplicates(df: pd.DataFrame, mapping: dict[str, str]) -> dict[str, Any]:
    exact_duplicates = int(df.duplicated().sum())

    key_duplicates = None
    conflicting_key_duplicates = None
    if "consumer_id" in mapping and "bill_month" in mapping:
        id_col = mapping["consumer_id"]
        month_col = mapping["bill_month"]
        key_dup_mask = df.duplicated(subset=[id_col, month_col], keep=False)
        key_duplicates = int(df.duplicated(subset=[id_col, month_col]).sum())
        if key_duplicates > 0:
            non_key_cols = [c for c in df.columns if c not in {id_col, month_col, "_source_file"}]
            if non_key_cols:
                dup_df = df.loc[key_dup_mask]
                conflicting_groups = (
                    dup_df.groupby([id_col, month_col], dropna=False)[non_key_cols]
                    .nunique(dropna=False)
                    .gt(1)
                    .any(axis=1)
                    .sum()
                )
                conflicting_key_duplicates = int(conflicting_groups)

    missing_by_month: list[dict[str, Any]] = []
    if "bill_month" in mapping:
        months = parse_bill_month_series(df[mapping["bill_month"]]).fillna("<MISSING>")
        target_cols = [
            mapping[k]
            for k in ("solar_generation", "gross_consumption", "import_units", "export_units")
            if k in mapping
        ]
        m_df = df.assign(_bill_month=months)
        grouped = m_df.groupby("_bill_month", dropna=False)
        rows = []
        for month_val, grp in grouped:
            entry: dict[str, Any] = {"bill_month": str(month_val), "rows": len(grp)}
            for col in target_cols:
                entry[f"missing_{col}"] = int(grp[col].isna().sum())
            rows.append(entry)
        missing_by_month = sorted(rows, key=lambda r: r["bill_month"])

    return {
        "exact_duplicate_rows": exact_duplicates,
        "duplicate_consumer_month_keys": key_duplicates,
        "conflicting_consumer_month_groups": conflicting_key_duplicates,
        "rows_with_any_missing": int(df.isna().any(axis=1).sum()),
        "missing_by_month": missing_by_month,
    }


def analyze_consumers_and_categories(df: pd.DataFrame, mapping: dict[str, str]) -> dict[str, Any]:
    result: dict[str, Any] = {"consumers": {}, "categorical_distributions": {}, "sanctioned_load": {}}

    if "consumer_id" in mapping:
        cid = mapping["consumer_id"]
        n_consumers = int(df[cid].nunique(dropna=True))
        counts = df.groupby(cid, dropna=True).size()
        months_per_consumer = _numeric_summary(counts)

        stability: dict[str, int] = {}
        for field in ("location", "tariff", "phase", "installed_capacity", "sanctioned_load"):
            if field in mapping:
                col = mapping[field]
                varying = int((df.groupby(cid, dropna=True)[col].nunique(dropna=True) > 1).sum())
                stability[field] = varying

        result["consumers"] = {
            "unique_consumers": n_consumers,
            "months_per_consumer": months_per_consumer,
            "months_count_histogram": {str(k): int(v) for k, v in counts.value_counts().sort_index().items()},
            "consumers_with_changing_attributes": stability,
        }

    for field in CATEGORICAL_FIELDS:
        if field in mapping:
            col = mapping[field]
            vc = df[col].astype("string").fillna("<MISSING>").value_counts(dropna=False)
            total = max(len(df), 1)
            result["categorical_distributions"][field] = [
                {"value": str(idx), "rows": int(cnt), "pct": round(float(cnt / total * 100.0), 2)}
                for idx, cnt in vc.items()
            ]

    if "sanctioned_load" in mapping:
        col = mapping["sanctioned_load"]
        load_num = pd.to_numeric(df[col], errors="coerce")
        vc = load_num.value_counts(dropna=False).head(25)
        result["sanctioned_load"] = {
            "summary": _numeric_summary(load_num),
            "top_values": [
                {
                    "load": None if pd.isna(idx) else float(idx),
                    "rows": int(cnt),
                    "pct": round(float(cnt / max(len(df), 1) * 100.0), 2),
                }
                for idx, cnt in vc.items()
            ],
        }

    return result


def analyze_energy_and_specific_yield(df: pd.DataFrame, mapping: dict[str, str]) -> dict[str, Any]:
    numeric_stats: dict[str, Any] = {}
    for field in NUMERIC_METRICS:
        if field in mapping:
            numeric_stats[field] = _numeric_summary(df[mapping[field]])

    consumer_capacity_stats = None
    if "consumer_id" in mapping and "installed_capacity" in mapping:
        cap_per_consumer = (
            df.assign(_cap=pd.to_numeric(df[mapping["installed_capacity"]], errors="coerce"))
            .groupby(mapping["consumer_id"], dropna=True)["_cap"]
            .median()
        )
        consumer_capacity_stats = _numeric_summary(cap_per_consumer)

    specific_yield_summary = None
    monthly_yield_table: list[dict[str, Any]] = []
    location_yield_table: list[dict[str, Any]] = []

    if "solar_generation" in mapping and "installed_capacity" in mapping:
        gen = pd.to_numeric(df[mapping["solar_generation"]], errors="coerce")
        cap = pd.to_numeric(df[mapping["installed_capacity"]], errors="coerce")
        valid = gen.notna() & cap.notna() & (cap > 0)
        sy = pd.Series(np.nan, index=df.index, dtype="float64")
        sy.loc[valid] = gen.loc[valid] / cap.loc[valid]
        specific_yield_summary = _numeric_summary(sy)

        work = pd.DataFrame({"sy": sy, "gen": gen, "cap": cap}, index=df.index)
        if "bill_month" in mapping:
            work["bill_month"] = parse_bill_month_series(df[mapping["bill_month"]]).fillna("<MISSING>")
            m_grp = (
                work.dropna(subset=["sy"])
                .groupby("bill_month", dropna=False)["sy"]
                .agg(
                    rows="count",
                    mean="mean",
                    p10=lambda s: float(np.percentile(s, 10)),
                    p25=lambda s: float(np.percentile(s, 25)),
                    median="median",
                    p75=lambda s: float(np.percentile(s, 75)),
                    p90=lambda s: float(np.percentile(s, 90)),
                )
                .reset_index()
                .sort_values("bill_month")
            )
            monthly_yield_table = m_df_to_records(m_grp)

        if "location" in mapping:
            work["location"] = df[mapping["location"]].astype("string").fillna("<MISSING>")
            l_grp = (
                work.dropna(subset=["sy"])
                .groupby("location", dropna=False)["sy"]
                .agg(
                    rows="count",
                    mean="mean",
                    median="median",
                    std=lambda s: float(s.std(ddof=1)) if len(s) > 1 else 0.0,
                    p10=lambda s: float(np.percentile(s, 10)),
                    p90=lambda s: float(np.percentile(s, 90)),
                )
                .reset_index()
                .sort_values("rows", ascending=False)
                .head(30)
            )
            location_yield_table = m_df_to_records(l_grp)

    return {
        "numeric_distributions": numeric_stats,
        "consumer_level_capacity_summary": consumer_capacity_stats,
        "specific_yield_kwh_per_kwp": specific_yield_summary,
        "monthly_specific_yield": monthly_yield_table,
        "location_specific_yield": location_yield_table,
    }


def m_df_to_records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    records = frame.to_dict(orient="records")
    cleaned: list[dict[str, Any]] = []
    for row in records:
        out: dict[str, Any] = {}
        for k, v in row.items():
            if isinstance(v, (np.floating, float)):
                out[str(k)] = round(float(v), 4)
            elif isinstance(v, (np.integer, int)):
                out[str(k)] = int(v)
            else:
                out[str(k)] = str(v)
        cleaned.append(out)
    return cleaned


def analyze_outliers_and_anomalies(df: pd.DataFrame, mapping: dict[str, str]) -> dict[str, Any]:
    flags: dict[str, int] = {}

    def _num(field: str) -> pd.Series | None:
        if field not in mapping:
            return None
        return pd.to_numeric(df[mapping[field]], errors="coerce")

    gen = _num("solar_generation")
    cons = _num("gross_consumption")
    imp = _num("import_units")
    exp = _num("export_units")
    cap = _num("installed_capacity")
    load = _num("sanctioned_load")

    for name, ser in (
        ("solar_generation", gen),
        ("gross_consumption", cons),
        ("import_units", imp),
        ("export_units", exp),
        ("installed_capacity", cap),
        ("sanctioned_load", load),
    ):
        if ser is not None:
            flags[f"negative_{name}"] = int((ser < 0).sum())

    if gen is not None and cap is not None:
        flags["positive_gen_with_nonpositive_capacity"] = int(((gen > 0) & (cap <= 0)).sum())
        flags["zero_gen_with_positive_capacity"] = int(((gen == 0) & (cap > 0)).sum())
        valid = (cap > 0) & gen.notna()
        sy = pd.Series(np.nan, index=df.index)
        sy.loc[valid] = gen.loc[valid] / cap.loc[valid]
        flags["implausible_high_specific_yield_gt_220_kwh_per_kwp"] = int((sy > 220.0).sum())
        flags["suspicious_low_specific_yield_lt_10_kwh_per_kwp"] = int(
            ((sy >= 0) & (sy < 10.0)).sum()
        )

    if cap is not None and load is not None:
        flags["capacity_exceeds_sanctioned_load"] = int(((cap > load) & (load > 0)).sum())

    if gen is not None and exp is not None:
        flags["export_exceeds_solar_generation"] = int((exp > gen + 1e-6).sum())

    if cons is not None and imp is not None:
        flags["import_exceeds_gross_consumption"] = int((imp > cons + 1e-6).sum())

    iqr_outliers: dict[str, dict[str, Any]] = {}
    for name, ser in (
        ("solar_generation", gen),
        ("gross_consumption", cons),
        ("import_units", imp),
        ("export_units", exp),
        ("installed_capacity", cap),
        ("sanctioned_load", load),
    ):
        if ser is None:
            continue
        clean = ser.dropna()
        if len(clean) < 4:
            continue
        q1 = float(np.percentile(clean, 25))
        q3 = float(np.percentile(clean, 75))
        iqr = q3 - q1
        lower_15 = q1 - 1.5 * iqr
        upper_15 = q3 + 1.5 * iqr
        upper_30 = q3 + 3.0 * iqr
        iqr_outliers[name] = {
            "q1": round(q1, 3),
            "q3": round(q3, 3),
            "iqr": round(iqr, 3),
            "outliers_1_5_iqr_count": int(((clean < lower_15) | (clean > upper_15)).sum()),
            "extreme_high_3_0_iqr_count": int((clean > upper_30).sum()),
        }

    return {"physical_rule_flags": flags, "iqr_outliers": iqr_outliers}


def analyze_correlations(df: pd.DataFrame, mapping: dict[str, str]) -> dict[str, Any]:
    num_df = pd.DataFrame(index=df.index)
    for field in NUMERIC_METRICS:
        if field in mapping:
            num_df[field] = pd.to_numeric(df[mapping[field]], errors="coerce")

    if "solar_generation" in num_df and "installed_capacity" in num_df:
        cap = num_df["installed_capacity"]
        num_df["specific_yield"] = np.where(cap > 0, num_df["solar_generation"] / cap, np.nan)

    if "solar_generation" in num_df and "export_units" in num_df:
        gen = num_df["solar_generation"]
        num_df["self_consumption_ratio"] = np.where(
            gen > 0, (gen - num_df["export_units"]) / gen, np.nan
        )

    valid_cols = [c for c in num_df.columns if num_df[c].notna().sum() >= 3 and num_df[c].nunique() > 1]
    if len(valid_cols) < 2:
        return {"evaluated": False, "reason": "Fewer than 2 non-constant numeric features available."}

    sub = num_df[valid_cols]
    pearson = sub.corr(method="pearson").round(4)
    spearman = sub.corr(method="spearman").round(4)

    return {
        "evaluated": True,
        "columns": valid_cols,
        "pearson": pearson.to_dict(),
        "spearman": spearman.to_dict(),
        "pearson_df": pearson,
        "spearman_df": spearman,
    }
