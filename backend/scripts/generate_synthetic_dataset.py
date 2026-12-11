"""Generate a SYNTHETIC stand-in for Dataset S5 (rooftop_solar_monthly).

Why this exists
---------------
The real Dataset S5 is restricted to registered hackathon teams and must never be committed,
shared, or uploaded to AI tools. This script produces a fake dataset with the *same schema,
split layout and quirks* (duplicate test keys, empty posting dates, data-quality glitches) so
the whole pipeline - EDA, training, submission, scoring and the DISCOM dashboard - can be built
and demonstrated before (or without) the real data.

Everything it writes is clearly marked synthetic (_SYNTHETIC_MANIFEST.json), and the training
pipeline and API label any model trained on it as "synthetic". Do not present results from this
data as real-world accuracy.

Physics used (all documented assumptions)
-----------------------------------------
generation  = capacity x specific_yield(location, month) x performance_ratio(consumer)
              x shading(consumer) x weather_shock(location, month) x noise, plus rare outages
consumption = base(load, tariff) x seasonal_profile(month) ** cooling_intensity(consumer) x noise
self-use    = min(generation x overlap(consumer), daytime_share(consumer) x consumption)
export      = generation - self-use ; import = consumption - self-use
Meter readings are integers, so G - C = E - I holds to within rounding, as in real bills.

Usage (from backend/):
    uv run python -m scripts.generate_synthetic_dataset
    uv run python -m scripts.generate_synthetic_dataset --consumers 1100 --seed 7 --out data/synthetic
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.config_loader import load_assumptions_config

MANIFEST_NAME = "_SYNTHETIC_MANIFEST.json"
DATA_FILE = "rooftop_solar_monthly.parquet"

LOCATION_WEIGHTS: dict[str, float] = {
    "Bhubaneswar": 0.24,
    "Cuttack": 0.14,
    "Puri": 0.07,
    "Khordha": 0.07,
    "Angul": 0.05,
    "Berhampur": 0.10,
    "Koraput": 0.04,
    "Sambalpur": 0.10,
    "Rourkela": 0.10,
    "Balasore": 0.09,
}
TARIFFS = ("LT Domestic", "LT General Purpose")
LOAD_LEVELS = np.array([1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15], dtype=float)


def _months(start: str = "2025-10", n: int = 12) -> list[pd.Timestamp]:
    first = pd.Timestamp(f"{start}-01")
    return [first + pd.DateOffset(months=i) for i in range(n)]


def _choose_capacity(rng: np.random.Generator, is_domestic: bool) -> float:
    if is_domestic:
        return float(rng.choice([1, 2, 3, 4, 5], p=[0.25, 0.30, 0.32, 0.06, 0.07]))
    return float(rng.choice([3, 5, 7, 10], p=[0.2, 0.3, 0.2, 0.3]))


def _choose_load(rng: np.random.Generator, capacity: float) -> float:
    extra = rng.choice([0, 1, 2, 4], p=[0.45, 0.30, 0.15, 0.10])
    target = capacity + extra
    return float(LOAD_LEVELS[np.searchsorted(LOAD_LEVELS, target, side="left").clip(0, len(LOAD_LEVELS) - 1)])


def generate(consumers: int = 1100, seed: int = 7) -> tuple[pd.DataFrame, dict[str, pd.DataFrame], pd.DataFrame]:
    """Return (all_labelled_rows, split_frames, hidden_test_answers)."""
    rng = np.random.default_rng(seed)
    assumptions = load_assumptions_config()
    months = _months()
    n_m = len(months)

    # "True" physics differs slightly from the public prior, so the model has something to learn
    loc_names = list(LOCATION_WEIGHTS)
    true_loc_mult = {
        loc: assumptions.location_yield_multipliers.get(loc.lower(), 1.0) * rng.normal(1.0, 0.03)
        for loc in loc_names
    }
    base_weights = np.array([assumptions.monthly_yield_weights[str(m.month)] for m in months])
    true_weights = base_weights * (1.0 + 0.04 * np.sin(np.arange(n_m) * 0.9 + rng.uniform(0, 3)))
    weather = {
        (loc, i): rng.normal(1.0, 0.10 if months[i].month in (6, 7, 8, 9) else 0.05)
        for loc in loc_names
        for i in range(n_m)
    }

    rows: list[dict[str, object]] = []
    codes = rng.choice(np.arange(100000, 999999), size=consumers, replace=False)
    for c in range(consumers):
        loc = str(rng.choice(loc_names, p=list(LOCATION_WEIGHTS.values())))
        is_dom = rng.random() < 0.88
        tariff = TARIFFS[0] if is_dom else TARIFFS[1]
        cap = _choose_capacity(rng, is_dom)
        load = _choose_load(rng, cap)
        phase = "3-Phase" if load > 5 or rng.random() < 0.15 else "1-Phase"

        perf = float(np.clip(rng.normal(1.0, 0.07), 0.75, 1.15))
        shading = float(rng.uniform(0.78, 0.92)) if rng.random() < 0.12 else 1.0
        if is_dom:
            base_cons = float(rng.lognormal(np.log(90 + 55 * load), 0.35))
            day_share = float(rng.uniform(0.30, 0.50))
        else:
            base_cons = float(rng.lognormal(np.log(150 * load**0.8), 0.40))
            day_share = float(rng.uniform(0.55, 0.80))
        overlap = float(rng.uniform(0.60, 0.95))
        cooling = float(rng.uniform(0.6, 1.4))
        profile = assumptions.monthly_consumption_profile["domestic" if is_dom else "commercial"]
        prof = np.array([profile[str(m.month)] for m in months]) ** cooling
        prof = prof / prof.mean()

        start_idx = int(rng.integers(1, 9)) if rng.random() < 0.15 else 0
        code = f"SOL{codes[c]:06d}"
        for i in range(start_idx, n_m):
            if rng.random() < 0.05:
                continue  # missing bill
            sy = 1440.0 * true_loc_mult[loc] * true_weights[i]
            gen = cap * sy * perf * shading * weather[(loc, i)] * rng.normal(1.0, 0.035)
            u = rng.random()
            if u < 0.003:
                gen = 0.0  # inverter/meter fault
            elif u < 0.018:
                gen *= rng.uniform(0.1, 0.7)  # partial outage
            cons = base_cons * prof[i] * rng.normal(1.0, 0.06)
            self_use = min(gen * overlap, day_share * cons)
            exp = max(0.0, gen - self_use)
            imp = max(0.0, cons - self_use)

            g_r, e_r, i_r = round(gen), round(exp), round(imp)
            gross = g_r - e_r + i_r
            if rng.random() < 0.03:
                gross += int(rng.choice([-3, -2, -1, 1, 2, 3]))  # reporting inconsistency
            day = int(rng.integers(1, 28))
            rows.append(
                {
                    "cons_code": code,
                    "pstng_date_new": months[i] + pd.Timedelta(days=day),
                    "location": loc,
                    "tariff": tariff,
                    "phase": phase,
                    "load": load,
                    "installed_capacity": cap,
                    "import_units": float(i_r),
                    "export_units": float(e_r),
                    "tot_sol_gen_units_kwh": float(g_r),
                    "gross_consumption": float(max(gross, 0)),
                }
            )

    df = pd.DataFrame(rows)

    # Data-quality glitches the EDA should catch
    n = len(df)
    neg = rng.choice(n, size=max(1, int(0.004 * n)), replace=False)
    df.loc[neg, "import_units"] = -df.loc[neg, "import_units"].abs()
    swap = rng.choice(n, size=max(1, int(0.003 * n)), replace=False)
    df.loc[swap, "export_units"] = df.loc[swap, "tot_sol_gen_units_kwh"] + rng.integers(5, 40, size=len(swap))
    miss_loc = rng.choice(n, size=max(1, int(0.005 * n)), replace=False)
    df.loc[miss_loc, "location"] = None

    # Consumer-disjoint 70/15/15 split, as in the portal data
    ids = np.array(sorted(df["cons_code"].unique()))
    rng.shuffle(ids)
    n_tr = round(0.70 * len(ids))
    n_va = round(0.15 * len(ids))
    split_of = {cid: "train" for cid in ids[:n_tr]}
    split_of.update({cid: "val" for cid in ids[n_tr : n_tr + n_va]})
    split_of.update({cid: "test" for cid in ids[n_tr + n_va :]})
    df["_split"] = df["cons_code"].map(split_of)

    # Revised bills: a few duplicated keys with slightly different values (all splits)
    dup_idx = rng.choice(n, size=max(2, int(0.003 * n)), replace=False)
    dups = df.loc[dup_idx].copy()
    for col in ("import_units", "export_units", "tot_sol_gen_units_kwh"):
        dups[col] = (dups[col] * rng.uniform(0.9, 1.1, size=len(dups))).round()
    dups["gross_consumption"] = dups["tot_sol_gen_units_kwh"] - dups["export_units"] + dups["import_units"]
    df = pd.concat([df, dups], ignore_index=True)

    test = df[df["_split"] == "test"].copy()
    # Two test rows with an empty posting date, as the Data Guide describes
    blank = rng.choice(test.index.to_numpy(), size=2, replace=False)
    df.loc[blank, "pstng_date_new"] = pd.NaT

    out_cols = [
        "cons_code",
        "pstng_date_new",
        "location",
        "tariff",
        "phase",
        "load",
        "installed_capacity",
        "import_units",
        "export_units",
        "tot_sol_gen_units_kwh",
        "gross_consumption",
    ]
    splits = {name: df.loc[df["_split"] == name, out_cols].reset_index(drop=True) for name in ("train", "val", "test")}
    answers = splits["test"][["cons_code", "pstng_date_new", "tot_sol_gen_units_kwh", "gross_consumption"]].copy()
    splits["test"] = splits["test"].drop(columns=["tot_sol_gen_units_kwh", "gross_consumption"])
    return df[out_cols], splits, answers


def write_dataset(out_dir: Path, consumers: int, seed: int) -> dict[str, object]:
    full, splits, answers = generate(consumers=consumers, seed=seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, frame in splits.items():
        (out_dir / name).mkdir(parents=True, exist_ok=True)
        frame.to_parquet(out_dir / name / DATA_FILE, index=False)

    (out_dir / "answers").mkdir(exist_ok=True)
    answers.to_parquet(out_dir / "answers" / "synthetic_test_answers.parquet", index=False)
    (out_dir / "preview").mkdir(exist_ok=True)
    splits["train"].head(200).to_csv(out_dir / "preview" / "preview_first_200_train_rows.csv", index=False)

    test_keys = splits["test"][["cons_code", "pstng_date_new"]].astype(str)
    manifest: dict[str, object] = {
        "synthetic": True,
        "warning": "SYNTHETIC DATA - generated, not real Odisha consumers. Do not report accuracy on it as real-world accuracy.",
        "generator": "backend/scripts/generate_synthetic_dataset.py",
        "seed": seed,
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "consumers": consumers,
        "period": "2025-10 to 2026-09",
        "rows": {name: len(frame) for name, frame in splits.items()},
        "total_rows": int(sum(len(f) for f in splits.values())),
        "test_distinct_keys": int(test_keys.drop_duplicates().shape[0]),
        "test_empty_posting_dates": int(splits["test"]["pstng_date_new"].isna().sum()),
        "schema": list(full.columns),
        "targets_withheld_in_test": ["tot_sol_gen_units_kwh", "gross_consumption"],
    }
    (out_dir / MANIFEST_NAME).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate a synthetic Dataset S5 stand-in (clearly labelled).")
    parser.add_argument("--out", type=Path, default=BACKEND_DIR / "data" / "synthetic")
    parser.add_argument("--consumers", type=int, default=1100)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args(argv)

    manifest = write_dataset(args.out, args.consumers, args.seed)
    print(json.dumps({k: manifest[k] for k in ("consumers", "rows", "total_rows", "test_distinct_keys")}, indent=2))
    print(f"Synthetic dataset written to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
