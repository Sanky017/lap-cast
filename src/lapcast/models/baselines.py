"""Past-only forecasting baselines with training-only residual intervals."""

from __future__ import annotations

import time

import numpy as np
import pandas as pd

from lapcast.models.base import ForecastModel, point_to_quantiles, residual_offsets


def _lag_columns(frame: pd.DataFrame) -> list[str]:
    columns = [column for column in frame if column.startswith("lap_time_lag_")]
    return sorted(columns, key=lambda column: int(column.rsplit("_", 1)[-1]))


def _history_delta(frame: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    lags = _lag_columns(frame)
    baseline = pd.to_numeric(frame.get("stint_baseline", 0.0), errors="coerce")
    if not isinstance(baseline, pd.Series):
        baseline = pd.Series(float(baseline), index=frame.index)
    if not lags:
        return np.full((len(frame), 1), np.nan), baseline.fillna(0.0).to_numpy(dtype=float)
    history = frame[lags].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float)
    return history, baseline.fillna(0.0).to_numpy(dtype=float)


def _persistence_point(frame: pd.DataFrame, horizon: int) -> np.ndarray:
    history, baseline = _history_delta(frame)
    valid = np.isfinite(history)
    first_valid = valid.argmax(axis=1)
    latest = history[np.arange(len(frame)), first_valid]
    latest = np.where(valid.any(axis=1), latest, baseline)
    latest_delta = latest - baseline
    return np.repeat(latest_delta[:, None], horizon, axis=1)


def _moving_average_point(frame: pd.DataFrame, horizon: int, window: int) -> np.ndarray:
    history, baseline = _history_delta(frame)
    recent = history[:, :window]
    valid = np.isfinite(recent)
    count = valid.sum(axis=1)
    means = np.divide(
        np.where(valid, recent, 0.0).sum(axis=1),
        count,
        out=baseline.copy(),
        where=count > 0,
    )
    return np.repeat((means - baseline)[:, None], horizon, axis=1)


class PersistenceModel(ForecastModel):
    name = "persistence"

    def fit(self, x: pd.DataFrame, y: np.ndarray) -> "PersistenceModel":
        started = time.perf_counter()
        target = self.target_matrix(y, self.horizon)
        points = _persistence_point(x, self.horizon)
        self.offsets = np.stack([
            residual_offsets(target[:, h] - points[:, h])
            for h in range(self.horizon)
        ])
        self.fit_seconds = time.perf_counter() - started
        self.size_bytes = int(self.offsets.nbytes)
        return self

    def predict(self, x: pd.DataFrame) -> np.ndarray:
        started = time.perf_counter()
        point = _persistence_point(x, self.horizon)
        output = np.stack([
            point_to_quantiles(point[:, h], self.offsets[h])
            for h in range(self.horizon)
        ], axis=1)
        self.predict_seconds += time.perf_counter() - started
        return output


class MovingAverageModel(ForecastModel):
    name = "moving_average"

    def __init__(self, horizon: int = 5, window: int = 3):
        super().__init__(horizon)
        self.window = max(1, window)

    def fit(self, x: pd.DataFrame, y: np.ndarray) -> "MovingAverageModel":
        started = time.perf_counter()
        target = self.target_matrix(y, self.horizon)
        points = _moving_average_point(x, self.horizon, self.window)
        self.offsets = np.stack([
            residual_offsets(target[:, h] - points[:, h])
            for h in range(self.horizon)
        ])
        self.fit_seconds = time.perf_counter() - started
        self.size_bytes = int(self.offsets.nbytes)
        return self

    def predict(self, x: pd.DataFrame) -> np.ndarray:
        started = time.perf_counter()
        point = _moving_average_point(x, self.horizon, self.window)
        output = np.stack([
            point_to_quantiles(point[:, h], self.offsets[h])
            for h in range(self.horizon)
        ], axis=1)
        self.predict_seconds += time.perf_counter() - started
        return output


class StintLinearModel(ForecastModel):
    """Extrapolate a per-row degradation slope using only its observed lag history."""

    name = "stint_linear"

    def _point(self, x: pd.DataFrame) -> np.ndarray:
        history, baseline = _history_delta(x)
        ages = pd.to_numeric(x.get("tyre_age", 0.0), errors="coerce")
        if not isinstance(ages, pd.Series):
            ages = pd.Series(float(ages), index=x.index)
        age_values = ages.fillna(0.0).to_numpy(dtype=float)
        points = np.zeros((len(x), self.horizon), dtype=float)
        for row in range(len(x)):
            values = history[row]
            valid = np.isfinite(values)
            values = values[valid]
            if values.size == 0:
                latest = baseline[row]
                slope = 0.0
            else:
                # lag_1 is most recent; infer the age of each earlier observed lap.
                recent_ages = age_values[row] - np.arange(values.size)
                latest = values[0]
                slope = float(np.polyfit(recent_ages, values, 1)[0]) if values.size > 1 else 0.0
            for step in range(self.horizon):
                points[row, step] = latest + slope * (step + 1) - baseline[row]
        return points

    def fit(self, x: pd.DataFrame, y: np.ndarray) -> "StintLinearModel":
        started = time.perf_counter()
        target = self.target_matrix(y, self.horizon)
        points = self._point(x)
        self.offsets = np.stack([
            residual_offsets(target[:, h] - points[:, h])
            for h in range(self.horizon)
        ])
        self.fit_seconds = time.perf_counter() - started
        self.size_bytes = int(self.offsets.nbytes)
        return self

    def predict(self, x: pd.DataFrame) -> np.ndarray:
        started = time.perf_counter()
        points = self._point(x)
        output = np.stack([
            point_to_quantiles(points[:, h], self.offsets[h])
            for h in range(self.horizon)
        ], axis=1)
        self.predict_seconds += time.perf_counter() - started
        return output
