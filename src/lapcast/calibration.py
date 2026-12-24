"""Race-disjoint conformal widening for p10/p50/p90 forecast intervals."""

from __future__ import annotations

import math

import numpy as np


class CalibratedForecastModel:
    """Serializable adapter applying a fitted calibrator to any LapCast estimator."""

    def __init__(self, model, calibrator: "RaceConformalCalibrator"):
        self.model = model
        self.calibrator = calibrator
        self.horizon = model.horizon
        self.name = getattr(model, "name", "calibrated_model")
        self.training_data_is_synthetic = getattr(model, "training_data_is_synthetic", None)

    def predict(self, x):
        return self.calibrator.transform(self.model.predict(x))

    @property
    def network(self):
        return self.model.network

    @property
    def lag_indices(self):
        return self.model.lag_indices

    @property
    def context_indices(self):
        return self.model.context_indices

    @property
    def encoder(self):
        return self.model.encoder

    @property
    def means(self):
        return self.model.means

    @property
    def scales(self):
        return self.model.scales

    @property
    def fit_seconds(self):
        return self.model.fit_seconds

    @property
    def predict_seconds(self):
        return self.model.predict_seconds

    @property
    def size_bytes(self):
        return self.model.size_bytes


class RaceConformalCalibrator:
    """Calibrate interval width using held-out race groups, without test-race leakage.

    For each horizon, compute nonconformity as the distance outside the p10-p90
    interval. Reduce each calibration race to its within-race target-coverage
    quantile, then use a finite-sample conformal order statistic over races. The
    learned margin widens p10/p90 symmetrically and leaves p50 unchanged.

    This is group-aware calibration, not a guarantee under changing regulations,
    distribution shift, or dependent race groups. It requires at least four
    calibration races for the default 80% target to have a finite correction.
    """

    def __init__(self, target_coverage: float = 0.8, minimum_races: int = 4):
        if not 0.0 < target_coverage < 1.0:
            raise ValueError("target_coverage must be between 0 and 1")
        if minimum_races < 1:
            raise ValueError("minimum_races must be at least one")
        self.target_coverage = target_coverage
        self.minimum_races = minimum_races
        self.margins_seconds: np.ndarray | None = None
        self.calibration_races: int = 0

    def fit(
        self,
        y_true: np.ndarray,
        quantile_predictions: np.ndarray,
        race_ids: np.ndarray,
    ) -> "RaceConformalCalibrator":
        truth = np.asarray(y_true, dtype=float)
        predictions = np.asarray(quantile_predictions, dtype=float)
        if truth.ndim == 1:
            truth = truth[:, None]
        if predictions.ndim == 2:
            predictions = predictions[:, None, :]
        if predictions.shape != (*truth.shape, 3):
            raise ValueError("Expected quantiles with shape (rows, horizons, 3)")
        if not np.isfinite(truth).all() or not np.isfinite(predictions).all():
            raise ValueError("Calibration targets and quantile predictions must be finite")
        predictions = np.sort(predictions, axis=-1)
        races = np.asarray(race_ids).astype(str)
        if len(races) != len(truth):
            raise ValueError("race_ids length must match y_true rows")
        unique_races = np.unique(races)
        if len(unique_races) < self.minimum_races:
            raise ValueError(
                f"Need at least {self.minimum_races} distinct calibration races; "
                f"received {len(unique_races)}"
            )

        horizon_margins = []
        for horizon in range(truth.shape[1]):
            lower = predictions[:, horizon, 0]
            upper = predictions[:, horizon, 2]
            scores = np.maximum.reduce(
                [lower - truth[:, horizon], truth[:, horizon] - upper, np.zeros(len(truth))]
            )
            race_scores = np.asarray(
                [
                    np.quantile(scores[races == race], self.target_coverage)
                    for race in unique_races
                ],
                dtype=float,
            )
            # Split-conformal finite-sample rank over race-level scores.
            rank = math.ceil((len(race_scores) + 1) * self.target_coverage)
            if rank > len(race_scores):
                margin = float("inf")
            else:
                margin = float(np.partition(race_scores, rank - 1)[rank - 1])
            horizon_margins.append(max(0.0, margin))

        self.margins_seconds = np.asarray(horizon_margins, dtype=float)
        self.calibration_races = int(len(unique_races))
        return self

    def transform(self, quantile_predictions: np.ndarray) -> np.ndarray:
        if self.margins_seconds is None:
            raise RuntimeError("Call fit before transform")
        predictions = np.asarray(quantile_predictions, dtype=float).copy()
        one_horizon = predictions.ndim == 2
        if one_horizon:
            predictions = predictions[:, None, :]
        if predictions.ndim != 3 or predictions.shape[-1] != 3:
            raise ValueError("Expected predictions with shape (rows, horizons, 3)")
        if not np.isfinite(predictions).all():
            raise ValueError("Quantile predictions must be finite")
        if predictions.shape[1] != len(self.margins_seconds):
            raise ValueError("Prediction horizon count differs from fitted calibrator")
        predictions[:, :, 0] -= self.margins_seconds[None, :]
        predictions[:, :, 2] += self.margins_seconds[None, :]
        predictions = np.sort(predictions, axis=-1)
        return predictions[:, 0, :] if one_horizon else predictions
