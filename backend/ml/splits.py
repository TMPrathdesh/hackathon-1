from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

from eda.loader import parse_bill_month_series


@dataclass(frozen=True)
class ConsumerSplits:
    train_df: pd.DataFrame
    val_df: pd.DataFrame
    test_df: pd.DataFrame
    train_consumers: int
    val_consumers: int
    test_consumers: int


def assert_no_consumer_leakage(
    train_df: pd.DataFrame,
    eval_df: pd.DataFrame,
    consumer_col: str,
) -> None:
    """Verify zero consumer overlap between train and evaluation splits."""
    train_ids = set(train_df[consumer_col].dropna().unique())
    eval_ids = set(eval_df[consumer_col].dropna().unique())
    overlap = train_ids.intersection(eval_ids)
    if overlap:
        raise AssertionError(
            f"Consumer-level leakage detected: {len(overlap)} overlapping consumer IDs."
        )


def make_consumer_splits(
    df: pd.DataFrame,
    consumer_col: str,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    random_state: int = 42,
) -> ConsumerSplits:
    """Split rows into 70/15/15 train/val/test strictly grouped by consumer_id."""
    if not np.isclose(train_ratio + val_ratio + test_ratio, 1.0, atol=1e-6):
        raise ValueError("train_ratio + val_ratio + test_ratio must equal 1.0")

    clean_df = df[df[consumer_col].notna()].copy().reset_index(drop=True)
    n_consumers = clean_df[consumer_col].nunique()
    if n_consumers < 3:
        raise ValueError(f"Need at least 3 unique consumers for 3-way split; got {n_consumers}")

    gss_outer = GroupShuffleSplit(
        n_splits=1,
        test_size=(val_ratio + test_ratio),
        random_state=random_state,
    )
    train_idx, temp_idx = next(gss_outer.split(clean_df, groups=clean_df[consumer_col]))
    train_df = clean_df.iloc[train_idx].reset_index(drop=True)
    temp_df = clean_df.iloc[temp_idx].reset_index(drop=True)

    rel_test = test_ratio / (val_ratio + test_ratio)
    if temp_df[consumer_col].nunique() >= 2:
        gss_inner = GroupShuffleSplit(
            n_splits=1,
            test_size=rel_test,
            random_state=random_state + 1,
        )
        val_idx, test_idx = next(gss_inner.split(temp_df, groups=temp_df[consumer_col]))
        val_df = temp_df.iloc[val_idx].reset_index(drop=True)
        test_df = temp_df.iloc[test_idx].reset_index(drop=True)
    else:
        val_df = temp_df.copy()
        test_df = temp_df.iloc[0:0].copy()

    assert_no_consumer_leakage(train_df, val_df, consumer_col)
    if len(test_df) > 0:
        assert_no_consumer_leakage(train_df, test_df, consumer_col)
        assert_no_consumer_leakage(val_df, test_df, consumer_col)

    return ConsumerSplits(
        train_df=train_df,
        val_df=val_df,
        test_df=test_df,
        train_consumers=int(train_df[consumer_col].nunique()),
        val_consumers=int(val_df[consumer_col].nunique()),
        test_consumers=int(test_df[consumer_col].nunique()),
    )


def make_chronological_split(
    df: pd.DataFrame,
    month_col: str,
    holdout_months: int = 2,
) -> tuple[pd.DataFrame, pd.DataFrame, list[str], list[str]]:
    """Hold out the latest `holdout_months` for chronological temporal validation."""
    months = parse_bill_month_series(df[month_col])
    valid_months = sorted({str(m) for m in months.dropna().unique()})
    if len(valid_months) <= holdout_months:
        raise ValueError(
            f"Need more than {holdout_months} distinct months for chronological split; got {len(valid_months)}"
        )

    cutoff_idx = len(valid_months) - holdout_months
    train_months = valid_months[:cutoff_idx]
    val_months = valid_months[cutoff_idx:]

    train_mask = months.isin(train_months)
    val_mask = months.isin(val_months)
    return (
        df.loc[train_mask].reset_index(drop=True),
        df.loc[val_mask].reset_index(drop=True),
        train_months,
        val_months,
    )
