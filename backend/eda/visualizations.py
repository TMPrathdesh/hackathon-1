from __future__ import annotations

import os
from pathlib import Path
from typing import Any

_MPL_CACHE = Path(__file__).resolve().parents[1] / ".cache" / "matplotlib"
_MPL_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(_MPL_CACHE))

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from eda.loader import parse_bill_month_series

plt.rcParams.update(
    {
        "figure.dpi": 150,
        "axes.titlesize": 11,
        "axes.labelsize": 9,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
    }
)


def _save_fig(fig: plt.Figure, out_path: Path) -> str:
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    return str(out_path)


def generate_visualizations(
    df: pd.DataFrame,
    mapping: dict[str, str],
    physics_res: dict[str, Any],
    corr_res: dict[str, Any],
    figures_dir: Path,
) -> list[str]:
    """Generate diagnostic EDA visualizations from actual data."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    generated: list[str] = []

    # 1. Missingness & Consumer-Month Coverage
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    miss_pct = (df.isna().mean() * 100.0).sort_values(ascending=True)
    axes[0].barh(miss_pct.index.astype(str), miss_pct.values, color="#0284c7")
    axes[0].set_title("Missing Values by Column (%)")
    axes[0].set_xlabel("Missing %")

    if "consumer_id" in mapping:
        counts = df.groupby(mapping["consumer_id"], dropna=True).size()
        vc = counts.value_counts().sort_index()
        axes[1].bar(vc.index.astype(str), vc.values, color="#0d9488")
        axes[1].set_title("Months Observed per Consumer")
        axes[1].set_xlabel("Record Count per Consumer")
        axes[1].set_ylabel("Number of Consumers")
    else:
        axes[1].text(0.5, 0.5, "No consumer_id column mapped", ha="center", va="center")
        axes[1].set_axis_off()
    generated.append(_save_fig(fig, figures_dir / "01_missingness_and_coverage.png"))

    # 2. Distributions of Core Energy & Capacity Metrics
    metrics = [
        ("installed_capacity", "Installed Capacity (kWp)"),
        ("solar_generation", "Monthly Solar Generation (kWh)"),
        ("gross_consumption", "Monthly Gross Consumption (kWh)"),
        ("import_units", "Monthly Import Units (kWh)"),
        ("export_units", "Monthly Export Units (kWh)"),
        ("sanctioned_load", "Sanctioned Load (kW)"),
    ]
    avail_metrics = [(k, lbl) for k, lbl in metrics if k in mapping]
    if avail_metrics:
        ncols = 3
        nrows = int(np.ceil(len(avail_metrics) / ncols))
        fig, axes_grid = plt.subplots(nrows, ncols, figsize=(13, 4 * nrows))
        axes_flat = np.atleast_1d(axes_grid).ravel()
        for idx, (field, label) in enumerate(avail_metrics):
            vals = pd.to_numeric(df[mapping[field]], errors="coerce").dropna()
            ax = axes_flat[idx]
            if len(vals) > 0:
                ax.hist(vals, bins=min(40, max(10, int(np.sqrt(len(vals))))), color="#2563eb", alpha=0.85)
                ax.axvline(vals.median(), color="#dc2626", linestyle="--", linewidth=1.2, label="Median")
                ax.legend(fontsize=7)
            ax.set_title(label)
            ax.set_ylabel("Rows")
        for idx in range(len(avail_metrics), len(axes_flat)):
            axes_flat[idx].set_axis_off()
        generated.append(_save_fig(fig, figures_dir / "02_distributions_energy_capacity.png"))

    # 3. Categorical Distributions (Location, Tariff, Phase)
    cat_fields = [f for f in ("location", "tariff", "phase") if f in mapping]
    if cat_fields:
        fig, axes_cat = plt.subplots(1, len(cat_fields), figsize=(5.2 * len(cat_fields), 4.5))
        axes_list = np.atleast_1d(axes_cat).ravel()
        for idx, field in enumerate(cat_fields):
            vc = (
                df[mapping[field]]
                .astype("string")
                .fillna("<MISSING>")
                .value_counts()
                .head(15)
                .sort_values(ascending=True)
            )
            axes_list[idx].barh(vc.index.astype(str), vc.values, color="#0369a1")
            axes_list[idx].set_title(f"Top {field.title()} Counts")
            axes_list[idx].set_xlabel("Rows")
        generated.append(_save_fig(fig, figures_dir / "03_categorical_distributions.png"))

    # 4. Monthly Specific Yield (kWh / kWp) Seasonality & Location Comparison
    if "solar_generation" in mapping and "installed_capacity" in mapping:
        gen = pd.to_numeric(df[mapping["solar_generation"]], errors="coerce")
        cap = pd.to_numeric(df[mapping["installed_capacity"]], errors="coerce")
        valid = gen.notna() & cap.notna() & (cap > 0)
        sy = gen[valid] / cap[valid]
        if len(sy) > 0:
            fig, axes_sy = plt.subplots(1, 2, figsize=(13, 4.8))
            if "bill_month" in mapping:
                months = parse_bill_month_series(df.loc[valid, mapping["bill_month"]]).fillna("<MISSING>")
                sy_df = pd.DataFrame({"month": months, "sy": sy})
                monthly = sy_df.groupby("month")["sy"].agg(
                    p25=lambda s: np.percentile(s, 25),
                    median="median",
                    p75=lambda s: np.percentile(s, 75),
                ).sort_index()
                x = np.arange(len(monthly))
                axes_sy[0].plot(x, monthly["median"], marker="o", color="#ea580c", label="Median kWh/kWp")
                axes_sy[0].fill_between(x, monthly["p25"], monthly["p75"], color="#fb923c", alpha=0.25, label="IQR")
                axes_sy[0].set_xticks(x)
                axes_sy[0].set_xticklabels(monthly.index, rotation=45, ha="right")
                axes_sy[0].set_title("Monthly Specific Yield (kWh / kWp)")
                axes_sy[0].set_ylabel("kWh / kWp / month")
                axes_sy[0].legend(fontsize=8)
            else:
                axes_sy[0].hist(sy, bins=30, color="#ea580c")
                axes_sy[0].set_title("Specific Yield Distribution")

            if "location" in mapping:
                locs = df.loc[valid, mapping["location"]].astype("string").fillna("<MISSING>")
                loc_df = pd.DataFrame({"location": locs, "sy": sy})
                top_locs = loc_df["location"].value_counts().head(12).index
                sub = loc_df[loc_df["location"].isin(top_locs)]
                loc_med = sub.groupby("location")["sy"].median().sort_values()
                axes_sy[1].barh(loc_med.index.astype(str), loc_med.values, color="#d97706")
                axes_sy[1].set_title("Median Specific Yield by Top Locations")
                axes_sy[1].set_xlabel("Median kWh / kWp / month")
            else:
                axes_sy[1].set_axis_off()
            generated.append(_save_fig(fig, figures_dir / "04_monthly_specific_yield.png"))

    # 5. Physical Conservation Balance Verification
    if physics_res.get("evaluated") and "sample_frame" in physics_res:
        sf: pd.DataFrame = physics_res["sample_frame"]
        fig, axes_ph = plt.subplots(1, 2, figsize=(12, 4.8))
        plot_df = sf.sample(min(len(sf), 5000), random_state=42)
        axes_ph[0].scatter(plot_df["rhs"], plot_df["lhs"], s=10, alpha=0.45, color="#0284c7")
        lims = [
            float(min(plot_df["rhs"].min(), plot_df["lhs"].min())),
            float(max(plot_df["rhs"].max(), plot_df["lhs"].max())),
        ]
        axes_ph[0].plot(lims, lims, "r--", linewidth=1.2, label="y = x (Exact Identity)")
        axes_ph[0].set_title("Solar Gen - Gross Cons vs Export - Import")
        axes_ph[0].set_xlabel("Export - Import (kWh)")
        axes_ph[0].set_ylabel("Solar Generation - Gross Consumption (kWh)")
        axes_ph[0].legend(fontsize=8)

        axes_ph[1].hist(sf["residual"], bins=40, color="#0f766e", alpha=0.85)
        axes_ph[1].axvline(0.0, color="#dc2626", linestyle="--", linewidth=1.2)
        axes_ph[1].set_title("Balance Residual Distribution (LHS - RHS)")
        axes_ph[1].set_xlabel("Residual (kWh)")
        axes_ph[1].set_ylabel("Rows")
        generated.append(_save_fig(fig, figures_dir / "05_physical_balance_verification.png"))

    # 6. Correlation Heatmaps (Pearson & Spearman)
    if corr_res.get("evaluated"):
        pearson_df: pd.DataFrame = corr_res["pearson_df"]
        spearman_df: pd.DataFrame = corr_res["spearman_df"]
        fig, axes_cor = plt.subplots(1, 2, figsize=(13, 5.5))
        for ax, mat, title in (
            (axes_cor[0], pearson_df, "Pearson Correlation"),
            (axes_cor[1], spearman_df, "Spearman Rank Correlation"),
        ):
            im = ax.imshow(mat.values, vmin=-1, vmax=1, cmap="coolwarm")
            ax.set_xticks(np.arange(len(mat.columns)))
            ax.set_yticks(np.arange(len(mat.index)))
            ax.set_xticklabels(mat.columns, rotation=45, ha="right", fontsize=7)
            ax.set_yticklabels(mat.index, fontsize=7)
            ax.set_title(title)
            for i in range(len(mat.index)):
                for j in range(len(mat.columns)):
                    val = mat.values[i, j]
                    if np.isfinite(val):
                        ax.text(j, i, f"{val:.2f}", ha="center", va="center", fontsize=6, color="black")
            fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
        generated.append(_save_fig(fig, figures_dir / "06_correlation_heatmap.png"))

    # 7. Outlier Diagnostics: Installed Capacity vs Solar Generation
    if "installed_capacity" in mapping and "solar_generation" in mapping:
        cap = pd.to_numeric(df[mapping["installed_capacity"]], errors="coerce")
        gen = pd.to_numeric(df[mapping["solar_generation"]], errors="coerce")
        valid = cap.notna() & gen.notna()
        if valid.sum() > 0:
            fig, ax = plt.subplots(figsize=(7.5, 5))
            sub_cap = cap[valid]
            sub_gen = gen[valid]
            sy = np.where(sub_cap > 0, sub_gen / sub_cap, np.nan)
            flagged = (sub_cap <= 0) | (sub_gen < 0) | (sy > 220.0)
            ax.scatter(sub_cap[~flagged], sub_gen[~flagged], s=12, alpha=0.45, color="#2563eb", label="Normal")
            if flagged.any():
                ax.scatter(sub_cap[flagged], sub_gen[flagged], s=22, alpha=0.85, color="#dc2626", label="Physical Flag")
            ax.set_title("Installed Capacity vs Monthly Solar Generation")
            ax.set_xlabel("Installed Capacity (kWp)")
            ax.set_ylabel("Monthly Solar Generation (kWh)")
            ax.legend(fontsize=8)
            generated.append(_save_fig(fig, figures_dir / "07_outlier_diagnostics.png"))

    return generated
