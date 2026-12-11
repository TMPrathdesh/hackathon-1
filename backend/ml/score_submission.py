"""Score a <TeamID>_S5_predictions.csv the way the organisers describe (WAPE primary, MAE secondary).

Works only where the true values are known, i.e. on the SYNTHETIC test split
(data/synthetic/answers/synthetic_test_answers.parquet). It lets the team rehearse the
Stage 2 submission format and scoring end to end before touching the real data.

Usage (from backend/):
    uv run python -m ml.score_submission --submission reports/submissions/TEAM01_S5_predictions.csv
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from ml.submit import _format_submission_dates


def score(submission_csv: Path, answers_file: Path) -> dict[str, float | int]:
    sub = pd.read_csv(submission_csv, dtype={"cons_code": str, "pstng_date_new": str}, keep_default_na=False)
    ans = pd.read_parquet(answers_file)
    ans["cons_code"] = ans["cons_code"].astype(str)
    ans["pstng_date_new"] = _format_submission_dates(ans["pstng_date_new"]).astype(str)
    truth = (
        ans.groupby(["cons_code", "pstng_date_new"], dropna=False)["tot_sol_gen_units_kwh"].mean().reset_index()
    )
    merged = truth.merge(sub, on=["cons_code", "pstng_date_new"], how="left")
    missing = int(merged["pred_solar_gen_kwh"].isna().sum())
    pred = pd.to_numeric(merged["pred_solar_gen_kwh"], errors="coerce").fillna(0.0).to_numpy()
    y = merged["tot_sol_gen_units_kwh"].to_numpy(dtype=float)
    wape = float(np.abs(y - pred).sum() / max(np.abs(y).sum(), 1e-9))
    mae = float(np.abs(y - pred).mean())
    return {
        "keys_scored": len(merged),
        "keys_missing_in_submission": missing,
        "wape": round(wape, 4),
        "wape_pct": round(100 * wape, 2),
        "mae_kwh": round(mae, 2),
    }


def main(argv: list[str] | None = None) -> int:
    backend_dir = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Score an S5 submission against synthetic answers.")
    parser.add_argument("--submission", type=Path, required=True)
    parser.add_argument(
        "--answers",
        type=Path,
        default=backend_dir / "data" / "synthetic" / "answers" / "synthetic_test_answers.parquet",
    )
    args = parser.parse_args(argv)
    if not args.answers.exists():
        print(f"Answers file not found: {args.answers}. Generate the synthetic dataset first.")
        return 1
    print(json.dumps(score(args.submission, args.answers), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
