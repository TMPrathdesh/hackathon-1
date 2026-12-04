from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import pandas as pd

from app.core.config import settings
from app.core.logging_config import setup_logging
from eda.schema import resolve_schema
from ml.features import standardize_canonical_frame
from ml.predict import DEFAULT_MODELS_DIR, predict_audit

logger = logging.getLogger("ml.submit")


def _format_submission_dates(series: pd.Series) -> pd.Series:
    """Format non-empty posting dates as YYYY-MM-DD while preserving empty values as ''."""
    if pd.api.types.is_datetime64_any_dtype(series):
        formatted = series.dt.strftime("%Y-%m-%d")
        return formatted.fillna("")

    parsed = pd.to_datetime(series, errors="coerce", format="mixed")
    out: list[str] = []
    for raw_val, dt_val in zip(series.tolist(), parsed.tolist()):
        if pd.isna(raw_val) or str(raw_val).strip() == "":
            out.append("")
        elif pd.notna(dt_val):
            out.append(dt_val.strftime("%Y-%m-%d"))
        else:
            out.append(str(raw_val).strip())
    return pd.Series(out, index=series.index, dtype="string")


def generate_s5_submission(
    test_file: Path,
    output_csv: Path,
    models_dir: Path = DEFAULT_MODELS_DIR,
) -> Path:
    """Generate Stage 2 Problem 5 prediction CSV (<TeamID>_S5_predictions.csv).

    Rules enforced from Data Guide Page 10 & 14:
    - Exact key columns: cons_code, pstng_date_new
    - Keep empty pstng_date_new values empty (YYYY-MM-DD for non-empty dates)
    - One row per distinct (cons_code, pstng_date_new) key
    - Prediction column: pred_solar_gen_kwh (finite, non-negative)
    """
    if not test_file.exists():
        raise FileNotFoundError(f"Test dataset file not found: {test_file}")

    raw_test = (
        pd.read_parquet(test_file)
        if test_file.suffix.lower() == ".parquet"
        else pd.read_csv(test_file)
    )
    if "cons_code" not in raw_test.columns or "pstng_date_new" not in raw_test.columns:
        raise ValueError("Test file must contain 'cons_code' and 'pstng_date_new' key columns.")

    schema = resolve_schema([str(c) for c in raw_test.columns])
    canon_test = standardize_canonical_frame(raw_test, schema.mapping)

    preds = predict_audit(canon_test, models_dir=models_dir, include_explanations=False)
    scored = pd.DataFrame(
        {
            "cons_code": raw_test["cons_code"].astype(str),
            "pstng_date_new": _format_submission_dates(raw_test["pstng_date_new"]),
            "pred_solar_gen_kwh": [max(0.0, float(p["solar_generation_kwh"])) for p in preds],
        }
    )

    # Deduplicate repeating test keys by averaging predictions while preserving empty dates
    grouped = (
        scored.groupby(["cons_code", "pstng_date_new"], dropna=False, sort=False)["pred_solar_gen_kwh"]
        .mean()
        .reset_index()
    )
    grouped["pred_solar_gen_kwh"] = grouped["pred_solar_gen_kwh"].round(4)

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    grouped.to_csv(output_csv, index=False, na_rep="")
    logger.info("Wrote %d distinct key predictions to %s", len(grouped), output_csv)
    return output_csv


def main(argv: list[str] | None = None) -> int:
    setup_logging(settings.log_level)
    backend_dir = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Generate Problem 5 Stage 2 submission CSV.")
    parser.add_argument(
        "--test-file",
        type=Path,
        default=backend_dir / "data" / "raw" / "test" / "rooftop_solar_monthly.parquet",
    )
    parser.add_argument("--team-id", type=str, default="TEAM01")
    parser.add_argument("--models-dir", type=Path, default=backend_dir / "models")
    parser.add_argument("--out-dir", type=Path, default=backend_dir / "reports" / "submissions")
    args = parser.parse_args(argv)

    out_path = args.out_dir / f"{args.team_id}_S5_predictions.csv"
    try:
        generate_s5_submission(args.test_file, out_path, models_dir=args.models_dir)
    except FileNotFoundError as exc:
        logger.warning("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
