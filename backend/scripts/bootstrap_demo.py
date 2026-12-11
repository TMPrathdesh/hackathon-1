"""One command to build the full demo on synthetic data.

    uv run python -m scripts.bootstrap_demo

Steps: generate the synthetic Dataset S5 stand-in -> run EDA -> train both ML pipelines ->
write a practice <TeamID>_S5_predictions.csv -> score it against the synthetic answers.
Everything produced is labelled SYNTHETIC. When you have the real Dataset S5, put it in
backend/data/raw/ and run EDA/training on that instead (see README).
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from eda.run_eda import run_eda_pipeline
from ml.score_submission import score
from ml.submit import generate_s5_submission
from ml.train import run_training_pipeline
from scripts.generate_synthetic_dataset import write_dataset


def main() -> int:
    data_dir = BACKEND_DIR / "data" / "synthetic"
    models_dir = BACKEND_DIR / "models"
    reports = BACKEND_DIR / "reports"
    t0 = time.perf_counter()

    print("[1/5] Generating synthetic dataset (clearly labelled, NOT real data)...")
    manifest = write_dataset(data_dir, consumers=1100, seed=7)
    print(f"      {manifest['total_rows']} bills from {manifest['consumers']} simulated consumers")

    print("[2/5] Running EDA...")
    run_eda_pipeline(raw_dir=data_dir, output_dir=reports / "eda")

    print("[3/5] Training Pipeline A (audit) and Pipeline B (simulation) - about a minute...")
    res = run_training_pipeline(raw_dir=data_dir, models_dir=models_dir, reports_dir=reports / "ml")
    ap = res["metrics"]["audit_pipeline"]
    print(f"      Pipeline A generation model: {ap['best_models']['solar_generation']}")

    print("[4/5] Writing practice submission file...")
    sub = reports / "submissions" / "SYNTH01_S5_predictions.csv"
    generate_s5_submission(data_dir / "test" / "rooftop_solar_monthly.parquet", sub, models_dir=models_dir)

    print("[5/5] Scoring it against the synthetic answers...")
    result = score(sub, data_dir / "answers" / "synthetic_test_answers.parquet")
    print(json.dumps(result, indent=2))
    print(f"Done in {time.perf_counter() - t0:.0f}s. Reports: {reports}. Restart the API to load the models.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
