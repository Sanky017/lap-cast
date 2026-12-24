"""Shared feature encoding and forecast utilities."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


class FeatureEncoder:
    """Fit-on-training encoder: median-impute numeric fields and one-hot categoricals."""

    def __init__(self):
        self.columns: list[str] = []
        self.medians: pd.Series | None = None
        self.categories: dict[str, list[str]] = {}
        self.output_columns: list[str] = []

    def fit(self, frame: pd.DataFrame) -> "FeatureEncoder":
        data = frame.copy()
        categorical = [column for column in data if not pd.api.types.is_numeric_dtype(data[column])]
        self.columns = list(data.columns)
        self.categories = {
            column: sorted(data[column].fillna("unknown").astype(str).unique().tolist())
            for column in categorical
        }
        numeric = data.drop(columns=categorical, errors="ignore").apply(pd.to_numeric, errors="coerce")
        self.medians = numeric.median().fillna(0.0)
        self.output_columns = list(numeric.columns)
        for column, values in self.categories.items():
            self.output_columns.extend(f"{column}={value}" for value in values)
        return self

    def transform(self, frame: pd.DataFrame) -> np.ndarray:
        data = frame.reindex(columns=self.columns).copy()
        categorical = set(self.categories)
        numeric = data.drop(columns=list(categorical), errors="ignore").apply(pd.to_numeric, errors="coerce")
        numeric = numeric.reindex(columns=self.medians.index).fillna(self.medians)
        output: list[np.ndarray] = [numeric.to_numpy(dtype=np.float32)]
        for column, values in self.categories.items():
            current = data[column].fillna("unknown").astype(str)
            output.append(np.column_stack([(current == value).to_numpy(dtype=np.float32) for value in values]))
        return np.concatenate(output, axis=1).astype(np.float32) if output else np.empty((len(data), 0), dtype=np.float32)


def residual_offsets(residuals: np.ndarray) -> np.ndarray:
    """Training-residual offsets for rough intervals; not a calibrated guarantee."""
    residuals = np.asarray(residuals, dtype=float).reshape(-1)
    if residuals.size == 0:
        return np.array([0.0, 0.0, 0.0])
    return np.quantile(residuals, [0.1, 0.5, 0.9])


def point_to_quantiles(points: np.ndarray, offsets: np.ndarray) -> np.ndarray:
    points = np.asarray(points, dtype=float)
    result = points[..., None] + np.asarray(offsets).reshape((1,) * points.ndim + (3,))
    # Avoid a crossing from noisy finite-sample residual quantiles.
    return np.sort(result, axis=-1)


class ForecastModel:
    """Minimal multi-horizon predictor interface used by training and evaluation."""

    name = "forecast_model"

    def __init__(self, horizon: int = 5):
        if horizon < 1:
            raise ValueError("horizon must be >= 1")
        self.horizon = horizon
        self.fit_seconds = 0.0
        self.predict_seconds = 0.0
        self.size_bytes = 0

    def fit(self, x: pd.DataFrame, y: np.ndarray) -> "ForecastModel":
        raise NotImplementedError

    def predict(self, x: pd.DataFrame) -> np.ndarray:
        """Return (rows, horizon, 3) p10/p50/p90 predictions."""
        raise NotImplementedError

    @staticmethod
    def target_matrix(y: Any, horizon: int) -> np.ndarray:
        values = np.asarray(y, dtype=np.float32)
        if values.ndim == 1:
            values = values[:, None]
        if values.shape[1] != horizon:
            raise ValueError(f"Expected target shape (n, {horizon}); got {values.shape}")
        return values
