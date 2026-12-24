"""Ridge and histogram-gradient-boosting multi-horizon estimators."""

from __future__ import annotations

import pickle
import time

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from lapcast.models.base import FeatureEncoder, ForecastModel, point_to_quantiles, residual_offsets


class _SklearnForecast(ForecastModel):
    estimator_type = Ridge
    name = "sklearn"

    def __init__(self, horizon: int = 5, **kwargs):
        super().__init__(horizon)
        self.kwargs = kwargs

    def fit(self, x: pd.DataFrame, y: np.ndarray) -> "_SklearnForecast":
        started = time.perf_counter()
        target = self.target_matrix(y, self.horizon)
        self.encoder = FeatureEncoder().fit(x)
        matrix = self.encoder.transform(x)
        self.models = []
        self.offsets = []
        self.train_residuals = []
        for h in range(self.horizon):
            estimator = self.make_estimator()
            estimator.fit(matrix, target[:, h])
            fitted = estimator.predict(matrix)
            self.models.append(estimator)
            self.offsets.append(residual_offsets(target[:, h] - fitted))
            self.train_residuals.append(target[:, h] - fitted)
        self.fit_seconds = time.perf_counter() - started
        self.size_bytes = len(pickle.dumps(self.models, protocol=pickle.HIGHEST_PROTOCOL))
        return self

    def make_estimator(self):
        raise NotImplementedError

    def predict(self, x: pd.DataFrame) -> np.ndarray:
        started = time.perf_counter()
        matrix = self.encoder.transform(x)
        result = []
        for horizon, estimator in enumerate(self.models):
            point = estimator.predict(matrix)
            result.append(point_to_quantiles(point, self.offsets[horizon]))
        self.predict_seconds += time.perf_counter() - started
        return np.stack(result, axis=1)


class RidgeModel(_SklearnForecast):
    name = "ridge"

    def make_estimator(self):
        return make_pipeline(StandardScaler(), Ridge(**self.kwargs))


class HistGradientBoostingModel(_SklearnForecast):
    name = "hist_gradient_boosting"

    def __init__(self, horizon: int = 5, **kwargs):
        defaults = {"max_iter": 100, "max_leaf_nodes": 15, "l2_regularization": 1.0}
        defaults.update(kwargs)
        super().__init__(horizon, **defaults)

    def make_estimator(self):
        return HistGradientBoostingRegressor(random_state=42, **self.kwargs)
