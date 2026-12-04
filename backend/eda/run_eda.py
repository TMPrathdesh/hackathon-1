from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.logging_config import setup_logging
from eda.checks import (
    analyze_consumers_and_categories,
    analyze_correlations,
    analyze_dimensions_and_schema,
    analyze_energy_and_specific_yield,
    analyze_missing_and_duplicates,
    analyze_outliers_and_anomalies,
)
from eda.loader import load_raw_dataset
from eda.physics import verify_physical_relationships
from eda.report_builder import write_reports
from eda.schema import resolve_schema
from eda.visualizations import generate_visualizations

logger = logging.getLogger("eda.run")


def run_eda_pipeline(
    raw_dir: Path,
    output_dir: Path,
    explicit_file: Path | None = None,
    column_overrides: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Execute full read-only EDA pipeline and write reports + charts."""
    loaded = load_raw_dataset(raw_dir, explicit_file=explicit_file)
    df = loaded.df
    schema = resolve_schema([str(c) for c in df.columns], overrides=column_overrides)
    logger.info("Resolved schema mapping: %s", schema.mapping)
    if schema.unmapped_canonical:
        logger.warning("Unmapped canonical fields: %s", schema.unmapped_canonical)

    dimensions = analyze_dimensions_and_schema(
        df=df,
        source_files=[p.name for p in loaded.source_files],
        total_size_bytes=loaded.total_size_bytes,
    )
    missing_dup = analyze_missing_and_duplicates(df, schema.mapping)
    consumers = analyze_consumers_and_categories(df, schema.mapping)
    energy = analyze_energy_and_specific_yield(df, schema.mapping)
    outliers = analyze_outliers_and_anomalies(df, schema.mapping)
    physics = verify_physical_relationships(df, schema.mapping)
    correlations = analyze_correlations(df, schema.mapping)

    summary: dict[str, Any] = {
        "dimensions": dimensions,
        "schema": {
            "mapping": schema.mapping,
            "unmapped_canonical": schema.unmapped_canonical,
            "extra_columns": schema.extra_columns,
        },
        "missing_and_duplicates": missing_dup,
        "consumers": consumers,
        "energy": energy,
        "outliers": outliers,
        "physics": physics,
        "correlations": correlations,
    }

    figures_dir = output_dir / "figures"
    figure_paths = generate_visualizations(
        df=df,
        mapping=schema.mapping,
        physics_res=physics,
        corr_res=correlations,
        figures_dir=figures_dir,
    )
    report_paths = write_reports(summary=summary, figure_paths=figure_paths, output_dir=output_dir)

    return {
        "summary": summary,
        "figures": figure_paths,
        "reports": {k: str(v) for k, v in report_paths.items()},
    }


def main(argv: list[str] | None = None) -> int:
    setup_logging(settings.log_level)
    backend_dir = Path(__file__).resolve().parents[1]
    default_raw = backend_dir / "data" / "raw"
    default_out = backend_dir / "reports" / "eda"

    parser = argparse.ArgumentParser(description="Run Problem 5 Rooftop Solar EDA pipeline.")
    parser.add_argument("--raw-dir", type=Path, default=default_raw, help="Directory containing raw dataset files.")
    parser.add_argument("--input-file", type=Path, default=None, help="Optional explicit raw dataset file path.")
    parser.add_argument("--output-dir", type=Path, default=default_out, help="Directory for generated EDA reports and charts.")
    parser.add_argument("--column-map", type=str, default=None, help="Optional JSON string mapping canonical fields to raw columns.")
    args = parser.parse_args(argv)

    overrides = json.loads(args.column_map) if args.column_map else None

    try:
        result = run_eda_pipeline(
            raw_dir=args.raw_dir,
            output_dir=args.output_dir,
            explicit_file=args.input_file,
            column_overrides=overrides,
        )
    except FileNotFoundError as exc:
        logger.warning("%s", exc)
        logger.info("Place rooftop_solar_monthly (.csv/.parquet/.xlsx) in %s and re-run.", args.raw_dir)
        return 1

    logger.info("EDA complete. Reports written to %s", args.output_dir)
    for label, path in result["reports"].items():
        logger.info("  %s: %s", label, path)
    logger.info("Generated %d figure(s) in %s", len(result["figures"]), args.output_dir / "figures")
    return 0


if __name__ == "__main__":
    sys.exit(main())
