from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

logger = logging.getLogger("eda.loader")

SUPPORTED_EXTENSIONS: tuple[str, ...] = (".parquet", ".csv", ".xlsx", ".xls", ".feather", ".json")


@dataclass(frozen=True)
class LoadedDataset:
    df: pd.DataFrame
    source_files: list[Path]
    total_size_bytes: int


def discover_dataset_files(raw_dir: Path, explicit_file: Path | None = None) -> list[Path]:
    """Find dataset file(s) in raw_dir (including train/val/test subfolders) read-only."""
    if explicit_file is not None:
        if not explicit_file.exists():
            raise FileNotFoundError(f"Dataset file not found: {explicit_file}")
        return [explicit_file]

    if not raw_dir.exists():
        return []

    # Exclude sample previews if full train/val/test files exist
    all_files = [
        p
        for p in sorted(raw_dir.rglob("*"))
        if p.is_file() and p.name != ".gitkeep" and p.suffix.lower() in SUPPORTED_EXTENSIONS
    ]
    if not all_files:
        return []

    non_samples = [p for p in all_files if "samples" not in {part.lower() for part in p.parts}]
    candidates = non_samples if non_samples else all_files

    preferred = [p for p in candidates if "rooftop_solar" in p.stem.lower()]
    return preferred if preferred else candidates


def _read_single_file(path: Path) -> pd.DataFrame:
    ext = path.suffix.lower()
    if ext == ".parquet":
        return pd.read_parquet(path)
    if ext == ".csv":
        return pd.read_csv(path)
    if ext in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    if ext == ".feather":
        return pd.read_feather(path)
    if ext == ".json":
        return pd.read_json(path)
    raise ValueError(f"Unsupported file extension: {ext}")


def load_raw_dataset(
    raw_dir: Path,
    explicit_file: Path | None = None,
    include_test_split: bool = True,
) -> LoadedDataset:
    """Load raw dataset read-only. Concatenates split files if multiple matching files exist."""
    files = discover_dataset_files(raw_dir, explicit_file=explicit_file)
    if not include_test_split:
        files = [p for p in files if "test" not in {part.lower() for part in p.parts}]

    if not files:
        raise FileNotFoundError(
            f"No supported dataset files ({', '.join(SUPPORTED_EXTENSIONS)}) found in {raw_dir}."
        )

    frames: list[pd.DataFrame] = []
    total_bytes = 0
    for path in files:
        total_bytes += path.stat().st_size
        logger.info("Reading raw dataset file (read-only): %s", path)
        part = _read_single_file(path)
        if len(files) > 1:
            part = part.copy()
            part["_source_file"] = str(path.relative_to(raw_dir)) if path.is_relative_to(raw_dir) else path.name
        frames.append(part)

    df = frames[0] if len(frames) == 1 else pd.concat(frames, ignore_index=True)
    return LoadedDataset(df=df, source_files=files, total_size_bytes=total_bytes)


def parse_bill_month_series(series: pd.Series) -> pd.Series:
    """Parse bill month or posting date values into sortable YYYY-MM strings where possible."""
    as_str = series.astype("string").str.strip()
    parsed = pd.to_datetime(as_str, errors="coerce", format="mixed")
    if parsed.notna().sum() >= 0.5 * max(series.notna().sum(), 1):
        return parsed.dt.strftime("%Y-%m").astype("string")
    return as_str
