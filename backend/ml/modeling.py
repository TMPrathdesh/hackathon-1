from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from catboost import CatBoostRegressor
from lightgbm import LGBMRegressor
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OrdinalEncoder


@dataclass
class PreprocessedBundle:
    model_name: str
    estimator: Any
    preprocessor: ColumnTransformer | None
    feature_names: list[str]
    numeric_cols: list[str]
    categorical_cols: list[str]
    uses_catboost_native_cats: bool = False

    def transform_X(self, X: pd.DataFrame) -> pd.DataFrame:
        if self.uses_catboost_native_cats:
            out = X[self.numeric_cols + self.categorical_cols].copy()
            for col in self.numeric_cols:
                out[col] = pd.to_numeric(out[col], errors="coerce").fillna(0.0)
            for col in self.categorical_cols:
                out[col] = out[col].astype("string").fillna("UNKNOWN").astype(str)
            return out

        assert self.preprocessor is not None
        arr = self.preprocessor.transform(X[self.numeric_cols + self.categorical_cols])
        return pd.DataFrame(arr, columns=self.feature_names, index=X.index)

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        x_mat = self.transform_X(X)
        return np.asarray(self.estimator.predict(x_mat), dtype=float)


@dataclass
class EnsembleBundle:
    """Equal-weight average of the best candidate models (kept only if it beats the single best on validation)."""

    model_name: str
    members: list[PreprocessedBundle]

    @property
    def primary(self) -> PreprocessedBundle:
        return self.members[0]

    @property
    def feature_names(self) -> list[str]:
        return self.primary.feature_names

    @property
    def numeric_cols(self) -> list[str]:
        return self.primary.numeric_cols

    @property
    def categorical_cols(self) -> list[str]:
        return self.primary.categorical_cols

    @property
    def estimator(self) -> Any:
        return self.primary.estimator

    @property
    def uses_catboost_native_cats(self) -> bool:
        return self.primary.uses_catboost_native_cats

    def transform_X(self, X: pd.DataFrame) -> pd.DataFrame:
        return self.primary.transform_X(X)

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        preds = np.vstack([m.predict(X) for m in self.members])
        return preds.mean(axis=0)


class LocationMonthBaseline(BaseEstimator, RegressorMixin):
    """Transparent median-by-(location, month) fallback to global median baseline."""

    def __init__(self, group_cols: tuple[str, ...] = ("location", "month_num")) -> None:
        self.group_cols = group_cols
        self.group_medians_: dict[tuple[Any, ...], float] = {}
        self.global_median_: float = 0.0

    def fit(self, X: pd.DataFrame, y: np.ndarray) -> LocationMonthBaseline:
        work = X[list(self.group_cols)].copy()
        work["_y"] = np.asarray(y, dtype=float)
        self.global_median_ = float(np.nanmedian(work["_y"]))
        grouped = work.groupby(list(self.group_cols), dropna=False)["_y"].median()
        self.group_medians_ = {
            (k if isinstance(k, tuple) else (k,)): float(v) for k, v in grouped.items()
        }
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        preds = []
        cols = list(self.group_cols)
        for row in X[cols].itertuples(index=False, name=None):
            preds.append(self.group_medians_.get(row, self.global_median_))
        return np.asarray(preds, dtype=float)


@dataclass
class BaselineBundle:
    """Wraps the location x month median baseline so it can compete in model selection."""

    model_name: str
    estimator: LocationMonthBaseline
    feature_names: list[str]
    numeric_cols: list[str]
    categorical_cols: list[str]
    uses_catboost_native_cats: bool = False

    def transform_X(self, X: pd.DataFrame) -> pd.DataFrame:
        return X[list(self.estimator.group_cols)]

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return self.estimator.predict(X)


def fit_baseline_bundle(X_train: pd.DataFrame, y_train: np.ndarray) -> BaselineBundle:
    est = LocationMonthBaseline().fit(X_train, y_train)
    return BaselineBundle(
        model_name="baseline",
        estimator=est,
        feature_names=list(est.group_cols),
        numeric_cols=["month_num"],
        categorical_cols=["location"],
    )


def _make_preprocessor(numeric_cols: list[str], categorical_cols: list[str]) -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            ("num", SimpleImputer(strategy="median"), numeric_cols),
            (
                "cat",
                Pipeline(
                    steps=[
                        ("impute", SimpleImputer(strategy="constant", fill_value="UNKNOWN")),
                        (
                            "encode",
                            OrdinalEncoder(
                                handle_unknown="use_encoded_value",
                                unknown_value=-1,
                                encoded_missing_value=-1,
                            ),
                        ),
                    ]
                ),
                categorical_cols,
            ),
        ],
        remainder="drop",
    )


def fit_candidate_model(
    model_name: str,
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    numeric_cols: list[str],
    categorical_cols: list[str],
    random_state: int = 42,
    n_jobs: int = -1,
) -> PreprocessedBundle:
    """Fit one candidate model strictly on training data with proper categorical handling."""
    feature_names = numeric_cols + categorical_cols

    if model_name == "catboost":
        x_cb = X_train[feature_names].copy()
        for col in numeric_cols:
            x_cb[col] = pd.to_numeric(x_cb[col], errors="coerce").fillna(0.0)
        for col in categorical_cols:
            x_cb[col] = x_cb[col].astype("string").fillna("UNKNOWN").astype(str)

        cb = CatBoostRegressor(
            iterations=450,
            learning_rate=0.05,
            depth=6,
            loss_function="RMSE",
            random_seed=random_state,
            verbose=0,
            allow_writing_files=False,
        )
        cb.fit(x_cb, y_train, cat_features=categorical_cols)
        return PreprocessedBundle(
            model_name="catboost",
            estimator=cb,
            preprocessor=None,
            feature_names=feature_names,
            numeric_cols=numeric_cols,
            categorical_cols=categorical_cols,
            uses_catboost_native_cats=True,
        )

    pre = _make_preprocessor(numeric_cols, categorical_cols)
    x_mat = pd.DataFrame(
        pre.fit_transform(X_train[feature_names]),
        columns=feature_names,
        index=X_train.index,
    )

    if model_name == "lightgbm_regularized":
        est = LGBMRegressor(
            n_estimators=350,
            learning_rate=0.03,
            num_leaves=15,
            min_child_samples=60,
            reg_lambda=5.0,
            colsample_bytree=0.7,
            subsample=0.8,
            subsample_freq=1,
            random_state=random_state,
            n_jobs=n_jobs,
            verbose=-1,
        )
    elif model_name == "lightgbm":
        est = LGBMRegressor(
            n_estimators=400,
            learning_rate=0.05,
            num_leaves=31,
            min_child_samples=15,
            colsample_bytree=0.85,
            subsample=0.85,
            subsample_freq=1,
            random_state=random_state,
            n_jobs=n_jobs,
            verbose=-1,
        )
    elif model_name == "random_forest":
        est = RandomForestRegressor(
            n_estimators=200,
            min_samples_leaf=3,
            random_state=random_state,
            n_jobs=n_jobs,
        )
    elif model_name == "gradient_boosting":
        est = GradientBoostingRegressor(
            n_estimators=200,
            learning_rate=0.05,
            max_depth=4,
            subsample=0.85,
            random_state=random_state,
        )
    else:
        raise ValueError(f"Unknown model_name: {model_name}")

    est.fit(x_mat, y_train)
    return PreprocessedBundle(
        model_name=model_name,
        estimator=est,
        preprocessor=pre,
        feature_names=feature_names,
        numeric_cols=numeric_cols,
        categorical_cols=categorical_cols,
        uses_catboost_native_cats=False,
    )


def fit_quantile_lightgbm(
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    numeric_cols: list[str],
    categorical_cols: list[str],
    alpha: float,
    random_state: int = 42,
) -> PreprocessedBundle:
    """Fit a LightGBM quantile regressor (e.g., alpha=0.10 or 0.90) for uncertainty intervals."""
    feature_names = numeric_cols + categorical_cols
    pre = _make_preprocessor(numeric_cols, categorical_cols)
    x_mat = pd.DataFrame(
        pre.fit_transform(X_train[feature_names]),
        columns=feature_names,
        index=X_train.index,
    )
    est = LGBMRegressor(
        objective="quantile",
        alpha=alpha,
        n_estimators=300,
        learning_rate=0.05,
        num_leaves=31,
        min_child_samples=15,
        random_state=random_state,
        verbose=-1,
    )
    est.fit(x_mat, y_train)
    return PreprocessedBundle(
        model_name=f"lightgbm_q{int(alpha * 100)}",
        estimator=est,
        preprocessor=pre,
        feature_names=feature_names,
        numeric_cols=numeric_cols,
        categorical_cols=categorical_cols,
    )
