from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _format_num_table(numeric_distributions: dict[str, Any]) -> str:
    if not numeric_distributions:
        return "_No numeric columns resolved._\n"
    header = "| Metric | Count | Missing | Zeros | Negatives | Mean | Std | Min | P25 | Median | P75 | P95 | Max |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n"
    rows = []
    for name, s in numeric_distributions.items():
        if s.get("count", 0) == 0:
            rows.append(f"| `{name}` | 0 | {s.get('missing', 0)} | - | - | - | - | - | - | - | - | - | - |")
            continue
        rows.append(
            f"| `{name}` | {s['count']:,} | {s['missing']:,} | {s['zeros']:,} | {s['negatives']:,} | "
            f"{s['mean']:.2f} | {s['std']:.2f} | {s['min']:.2f} | {s['p25']:.2f} | "
            f"{s['p50']:.2f} | {s['p75']:.2f} | {s['p95']:.2f} | {s['max']:.2f} |"
        )
    return header + "\n".join(rows) + "\n"


def _build_recommendations(summary: dict[str, Any]) -> tuple[list[str], list[str]]:
    fe_recs: list[str] = []
    model_recs: list[str] = []

    schema_map = summary["schema"]["mapping"]
    physics = summary["physics"]
    outliers = summary["outliers"]["physical_rule_flags"]
    energy = summary["energy"]
    consumers = summary["consumers"].get("consumers", {})

    # Feature engineering recommendations grounded in observed findings
    if "bill_month" in schema_map:
        fe_recs.append(
            "**Cyclical & Seasonal Calendar Features:** Encode `bill_month` into month-of-year (`sin`/`cos`), days-in-month, and Odisha seasonal regimes (Summer Mar–May, Monsoon Jun–Sep, Post-Monsoon/Winter Oct–Feb) to capture observed monthly yield variation."
        )
    if "location" in schema_map:
        fe_recs.append(
            "**Public Irradiance Join (`location` × `month`):** Map resolved `location` values to monthly GHI / PVGIS specific-yield priors (`kWh/kWp/day`) and compute out-of-fold target-encoded location yield residuals."
        )
    if "installed_capacity" in schema_map and "sanctioned_load" in schema_map:
        fe_recs.append(
            "**Sizing & Regulatory Ratio Features:** Add `capacity_to_load_ratio = installed_capacity / sanctioned_load`, `phase_capacity_interaction`, and `capacity_x_days_in_month` so linear scaling with kWp is represented directly."
        )

    if physics.get("evaluated"):
        tol_pct = physics["within_1_0_kwh_pct"]
        if tol_pct >= 95.0:
            fe_recs.append(
                f"**Physical Conservation Features (Verified {tol_pct:.2f}% within 1 kWh):** Because `solar_generation - gross_consumption ≈ export_units - import_units` holds across the vast majority of records, decompose Problem 5 into physical quantities (`net_export = export_units - import_units`, `self_consumption_proxy`) in Audit/Test Mode."
            )
        else:
            fe_recs.append(
                f"**Discrepancy-Aware Regime Features ({tol_pct:.2f}% within 1 kWh):** The balance equation does NOT hold uniformly across all rows; inspect `tariff`/`location` breakdowns to create metering-regime indicators (e.g., net vs. gross metering or rollover/credit adjustments) rather than enforcing a hard equality constraint."
            )

    if consumers.get("unique_consumers"):
        fe_recs.append(
            "**Leakage-Free Consumer-Split Aggregations:** Split `70/15/15` strictly by `consumer_id` (`GroupKFold`). Never compute consumer-level historical target averages in features for unseen test consumers."
        )

    # Modeling recommendations grounded in observed findings
    model_recs.append(
        "**Dual-Mode Modeling Architecture:** Train (A) an **Audit / Held-Out Test Model** using `import_units` and `export_units` (available in the portal hidden test) alongside `location`, `bill_month`, `tariff`, `phase`, `sanctioned_load`, and `installed_capacity`, AND (B) a **Prospective Consumer Simulator** using only pre-solar inputs (`location`, `tariff`, `phase`, `sanctioned_load`, pre-solar consumption, candidate `installed_capacity`)."
    )
    model_recs.append(
        "**Physics-Informed Baseline + Residual Gradient Boosting:** Predict specific yield (`kWh/kWp`) via a transparent hierarchical baseline (`location × month` median yield × `installed_capacity`) and train `LightGBM` (including quantile objectives for P10/P50/P90 uncertainty bands) on the yield residual."
    )

    if any(v > 0 for v in outliers.values()):
        flagged_names = [f"{k}={v}" for k, v in outliers.items() if v > 0]
        model_recs.append(
            f"**Training-Set Hygiene & Robust Loss:** Observed physical flags ({', '.join(flagged_names)}). Keep raw data untouched; filter or winsorize corrupted training rows (e.g., negative readings or `specific_yield > 220`) during training while evaluating unfiltered held-out accuracy with MAE/Huber loss."
        )

    if energy.get("specific_yield_kwh_per_kwp"):
        sy = energy["specific_yield_kwh_per_kwp"]
        model_recs.append(
            f"**Target Normalization:** Observed `specific_yield` spans P25={sy['p25']:.1f} to P75={sy['p75']:.1f} kWh/kWp/month (median {sy['p50']:.1f}). Predicting `specific_yield` instead of raw `solar_generation` stabilizes variance across small (1–3 kWp) and large (>10 kWp) installations."
        )

    return fe_recs, model_recs


def write_reports(
    summary: dict[str, Any],
    figure_paths: list[str],
    output_dir: Path,
) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)

    # Strip non-JSON-serializable DataFrames before persisting summary JSON
    json_safe = json.loads(
        json.dumps(
            {
                **summary,
                "physics": {k: v for k, v in summary["physics"].items() if k != "sample_frame"},
                "correlations": {
                    k: v
                    for k, v in summary["correlations"].items()
                    if k not in {"pearson_df", "spearman_df"}
                },
            },
            default=str,
        )
    )
    json_path = output_dir / "summary_metrics.json"
    json_path.write_text(json.dumps(json_safe, indent=2), encoding="utf-8")

    dim = summary["dimensions"]
    schema = summary["schema"]
    miss = summary["missing_and_duplicates"]
    cons = summary["consumers"]
    energy = summary["energy"]
    outliers = summary["outliers"]
    physics = summary["physics"]
    fe_recs, model_recs = _build_recommendations(summary)

    # 1. Data Quality Report
    dq_lines = [
        "# Data Quality Report — Problem 5 (`rooftop_solar_monthly`)",
        "",
        f"- **Source files:** {', '.join(dim['source_files'])}",
        f"- **Dimensions:** {dim['rows']:,} rows × {dim['columns']} columns ({dim['memory_mb']} MB in memory, {dim['disk_size_mb']} MB on disk)",
        f"- **Exact duplicate rows:** {miss['exact_duplicate_rows']:,}",
        f"- **Duplicate `(consumer_id, bill_month)` keys:** {miss['duplicate_consumer_month_keys']}",
        f"- **Conflicting `(consumer_id, bill_month)` groups:** {miss['conflicting_consumer_month_groups']}",
        f"- **Rows with any missing value:** {miss['rows_with_any_missing']:,}",
        "",
        "## Column Schema & Missingness",
        "| Column | Dtype | Semantic Type | Non-Null | Missing | Missing % | Unique | Sample Values |",
        "|---|---|---|---:|---:|---:|---:|---|",
    ]
    for c in dim["schema_table"]:
        samples = ", ".join(c["sample_values"])
        dq_lines.append(
            f"| `{c['column']}` | `{c['dtype']}` | {c['semantic_type']} | {c['non_null']:,} | "
            f"{c['missing']:,} | {c['missing_pct']:.2f}% | {c['n_unique']:,} | {samples} |"
        )

    dq_lines += ["", "## Resolved Canonical Column Mapping", "| Canonical Field | Resolved Raw Column |", "|---|---|"]
    for canon, raw_col in schema["mapping"].items():
        dq_lines.append(f"| `{canon}` | `{raw_col}` |")
    if schema["unmapped_canonical"]:
        dq_lines.append(f"\n**Unmapped canonical fields:** {', '.join(schema['unmapped_canonical'])}")

    dq_lines += ["", "## Physical Rule & Impossible-Observation Flags", "| Rule Flag | Flagged Rows |", "|---|---:|"]
    for flag, cnt in outliers["physical_rule_flags"].items():
        dq_lines.append(f"| `{flag}` | {cnt:,} |")

    dq_lines += ["", "## Statistical IQR Outliers", "| Column | Q1 | Q3 | IQR | 1.5×IQR Outliers | >Q3 + 3×IQR Extreme |", "|---|---:|---:|---:|---:|---:|"]
    for col, o in outliers["iqr_outliers"].items():
        dq_lines.append(
            f"| `{col}` | {o['q1']:.2f} | {o['q3']:.2f} | {o['iqr']:.2f} | "
            f"{o['outliers_1_5_iqr_count']:,} | {o['extreme_high_3_0_iqr_count']:,} |"
        )

    dq_path = output_dir / "data_quality_report.md"
    dq_path.write_text("\n".join(dq_lines) + "\n", encoding="utf-8")

    # 2. Comprehensive EDA Report
    eda_lines = [
        "# Exploratory Data Analysis Report — Problem 5 (`rooftop_solar_monthly`)",
        "",
        "## 1. Dataset Overview",
        f"- **Rows / Columns:** {dim['rows']:,} rows × {dim['columns']} columns",
        f"- **Unique Consumers:** {cons.get('consumers', {}).get('unique_consumers', 'N/A')}",
        "",
        "## 2. Energy & Capacity Distributions",
        _format_num_table(energy["numeric_distributions"]),
    ]

    if energy.get("consumer_level_capacity_summary"):
        cap_c = energy["consumer_level_capacity_summary"]
        eda_lines += [
            "### Installed Capacity (Deduplicated per Consumer)",
            f"- **Consumers:** {cap_c['count']:,} | **Min:** {cap_c['min']:.2f} kWp | **Median:** {cap_c['p50']:.2f} kWp | **Mean:** {cap_c['mean']:.2f} kWp | **P95:** {cap_c['p95']:.2f} kWp | **Max:** {cap_c['max']:.2f} kWp",
            "",
        ]

    if energy.get("specific_yield_kwh_per_kwp"):
        sy = energy["specific_yield_kwh_per_kwp"]
        eda_lines += [
            "## 3. Monthly Generation per kWp (`solar_generation / installed_capacity`)",
            f"- **Count:** {sy['count']:,} | **Min:** {sy['min']:.2f} | **P25:** {sy['p25']:.2f} | **Median:** {sy['p50']:.2f} | **Mean:** {sy['mean']:.2f} | **P75:** {sy['p75']:.2f} | **P95:** {sy['p95']:.2f} | **Max:** {sy['max']:.2f} kWh/kWp/month",
            "",
        ]
        if energy["monthly_specific_yield"]:
            eda_lines += [
                "| Bill Month | Rows | Mean (kWh/kWp) | P25 | Median | P75 |",
                "|---|---:|---:|---:|---:|---:|",
            ]
            for r in energy["monthly_specific_yield"]:
                eda_lines.append(
                    f"| `{r['bill_month']}` | {r['rows']:,} | {r['mean']:.2f} | {r['p25']:.2f} | {r['median']:.2f} | {r['p75']:.2f} |"
                )
            eda_lines.append("")

    eda_lines.append("## 4. Location, Tariff, Phase & Sanctioned Load Distributions")
    for field, rows in cons.get("categorical_distributions", {}).items():
        eda_lines += [f"\n### `{field}`", "| Value | Rows | Share % |", "|---|---:|---:|"]
        for r in rows[:20]:
            eda_lines.append(f"| `{r['value']}` | {r['rows']:,} | {r['pct']:.2f}% |")

    eda_lines += ["", "## 5. Physical Relationship Verification"]
    if physics.get("evaluated"):
        rs = physics["residual_stats"]
        bnds = physics["self_consumption_bounds"]
        eda_lines += [
            f"Evaluated on **{physics['rows_evaluated']:,}** rows (skipped {physics['rows_skipped_null']:,} rows with missing values):",
            f"- **Exact match (`|residual| <= 1e-6`):** {physics['exact_match_count']:,} ({physics['exact_match_pct']:.2f}%)",
            f"- **Within 0.5 kWh:** {physics['within_0_5_kwh_count']:,} ({physics['within_0_5_kwh_pct']:.2f}%)",
            f"- **Within {physics['rounding_tolerance_kwh']} kWh:** {physics['within_1_0_kwh_count']:,} ({physics['within_1_0_kwh_pct']:.2f}%)",
            f"- **Residual (`(Solar Gen - Gross Cons) - (Export - Import)`) MAE:** {rs['mae']:.4f} kWh | **Median:** {rs['median']:.4f} | **P95 |res|:** {rs['p95_abs']:.4f} | **Max |res|:** {rs['max_abs']:.4f}",
            f"- **Sign/bound checks:** `gross - import < 0`: {bnds['negative_gross_minus_import_count']:,} | `gen - export < 0`: {bnds['negative_gen_minus_export_count']:,} | `export > gen`: {bnds['export_exceeds_generation_count']:,} | `import > gross`: {bnds['import_exceeds_gross_consumption_count']:,}",
            "",
        ]
    else:
        eda_lines += [f"_Not evaluated: {physics.get('reason')}_", ""]

    eda_lines += ["## 6. Correlation Analysis"]
    if summary["correlations"].get("evaluated"):
        cols = summary["correlations"]["columns"]
        pearson = summary["correlations"]["pearson"]
        eda_lines.append("| Feature | " + " | ".join(cols) + " |")
        eda_lines.append("|---|" + "|".join("---:" for _ in cols) + "|")
        for r_col in cols:
            vals = " | ".join(f"{pearson[r_col][c_col]:.2f}" for c_col in cols)
            eda_lines.append(f"| `{r_col}` | {vals} |")
        eda_lines.append("")
    else:
        eda_lines += [f"_Not evaluated: {summary['correlations'].get('reason')}_", ""]

    eda_lines += ["## 7. Feature Engineering Recommendations"]
    eda_lines += [f"- {rec}" for rec in fe_recs]
    eda_lines += ["", "## 8. Modeling Recommendations"]
    eda_lines += [f"- {rec}" for rec in model_recs]
    eda_lines += ["", "## 9. Generated Visualizations"]
    eda_lines += [f"- `{Path(p).name}`" for p in figure_paths]

    eda_path = output_dir / "eda_report.md"
    eda_path.write_text("\n".join(eda_lines) + "\n", encoding="utf-8")

    return {
        "eda_report": eda_path,
        "data_quality_report": dq_path,
        "summary_json": json_path,
    }
