import hashlib
import json
from pathlib import Path

import pandas as pd

from eda.run_eda import main as eda_main
from eda.run_eda import run_eda_pipeline
from eda.schema import resolve_schema


def test_schema_resolution_variants() -> None:
    cols = [
        "Masked Consumer ID",
        "Bill Month",
        "Location",
        "Tariff",
        "Phase",
        "Load",
        "Installed Capacity",
        "Import Units",
        "Export Units",
        "Solar Generation",
        "Gross Consumption",
    ]
    resolved = resolve_schema(cols)
    assert len(resolved.unmapped_canonical) == 0
    assert resolved.mapping["consumer_id"] == "Masked Consumer ID"
    assert resolved.mapping["installed_capacity"] == "Installed Capacity"
    assert resolved.mapping["solar_generation"] == "Solar Generation"


def test_eda_pipeline_verifies_physics_and_preserves_raw_file(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw"
    out_dir = tmp_path / "reports"
    raw_dir.mkdir(parents=True)

    # Deliberately mix exact-balance, rounding-diff, violation, duplicate, and outlier rows
    df = pd.DataFrame(
        [
            # Exact physics: self=120 -> cons=300=120+180, gen=320=120+200 -> (320-300)-(200-180)=0
            {
                "consumer_id": "C001",
                "bill_month": "2025-10",
                "location": "Bhubaneswar",
                "tariff": "Domestic",
                "phase": "1-Phase",
                "load": 3.0,
                "installed_capacity": 3.0,
                "import_units": 180.0,
                "export_units": 200.0,
                "solar_generation": 320.0,
                "gross_consumption": 300.0,
            },
            # Rounding diff of 0.4 kWh
            {
                "consumer_id": "C001",
                "bill_month": "2025-11",
                "location": "Bhubaneswar",
                "tariff": "Domestic",
                "phase": "1-Phase",
                "load": 3.0,
                "installed_capacity": 3.0,
                "import_units": 150.0,
                "export_units": 190.0,
                "solar_generation": 310.4,
                "gross_consumption": 270.0,
            },
            # Duplicate key (C001, 2025-11) + physics violation (export > gen, large residual)
            {
                "consumer_id": "C001",
                "bill_month": "2025-11",
                "location": "Bhubaneswar",
                "tariff": "Domestic",
                "phase": "1-Phase",
                "load": 3.0,
                "installed_capacity": 3.0,
                "import_units": 100.0,
                "export_units": 250.0,
                "solar_generation": 200.0,
                "gross_consumption": 260.0,
            },
            # Outlier: implausible specific yield (800 / 2 = 400 kWh/kWp) + missing gross_consumption
            {
                "consumer_id": "C002",
                "bill_month": "2025-12",
                "location": "Cuttack",
                "tariff": "Commercial",
                "phase": "3-Phase",
                "load": 5.0,
                "installed_capacity": 2.0,
                "import_units": 90.0,
                "export_units": 50.0,
                "solar_generation": 800.0,
                "gross_consumption": None,
            },
            # Negative value anomaly
            {
                "consumer_id": "C003",
                "bill_month": "2026-01",
                "location": "Puri",
                "tariff": "Domestic",
                "phase": "1-Phase",
                "load": 2.0,
                "installed_capacity": 2.0,
                "import_units": -5.0,
                "export_units": 40.0,
                "solar_generation": 180.0,
                "gross_consumption": 135.0,
            },
        ]
    )
    csv_path = raw_dir / "rooftop_solar_monthly.csv"
    df.to_csv(csv_path, index=False)
    before_hash = hashlib.sha256(csv_path.read_bytes()).hexdigest()

    result = run_eda_pipeline(raw_dir=raw_dir, output_dir=out_dir)

    after_hash = hashlib.sha256(csv_path.read_bytes()).hexdigest()
    assert before_hash == after_hash

    summary = result["summary"]
    assert summary["dimensions"]["rows"] == 5
    assert summary["missing_and_duplicates"]["duplicate_consumer_month_keys"] == 1
    assert summary["missing_and_duplicates"]["conflicting_consumer_month_groups"] == 1
    assert summary["outliers"]["physical_rule_flags"]["negative_import_units"] == 1
    assert summary["outliers"]["physical_rule_flags"]["export_exceeds_solar_generation"] == 1
    assert (
        summary["outliers"]["physical_rule_flags"]["implausible_high_specific_yield_gt_220_kwh_per_kwp"]
        == 1
    )

    physics = summary["physics"]
    assert physics["evaluated"] is True
    assert physics["rows_evaluated"] == 4
    assert physics["rows_skipped_null"] == 1
    assert physics["exact_match_count"] == 2  # row 0 and row 4 (180-135 == 40-(-5) == 45)
    assert physics["within_1_0_kwh_count"] == 3  # row 0, row 1, row 4
    assert physics["large_diff_gt_10_kwh_count"] == 1  # row 2

    assert Path(result["reports"]["eda_report"]).exists()
    assert Path(result["reports"]["data_quality_report"]).exists()
    summary_json = Path(result["reports"]["summary_json"])
    assert summary_json.exists()
    parsed = json.loads(summary_json.read_text(encoding="utf-8"))
    assert parsed["dimensions"]["rows"] == 5

    assert len(result["figures"]) == 7
    for fig in result["figures"]:
        assert Path(fig).exists() and Path(fig).stat().st_size > 0


def test_eda_main_exits_cleanly_when_raw_dir_empty(tmp_path: Path) -> None:
    empty_raw = tmp_path / "empty_raw"
    out_dir = tmp_path / "reports"
    empty_raw.mkdir(parents=True)

    exit_code = eda_main(["--raw-dir", str(empty_raw), "--output-dir", str(out_dir)])
    assert exit_code == 1
    assert not out_dir.exists()
