from __future__ import annotations

import numpy as np
import pandas as pd

from lapcast.evaluation import grouped_race_splits, paired_race_bootstrap, regression_metrics, temporal_split
from lapcast.models.baselines import MovingAverageModel, PersistenceModel, StintLinearModel


def sample_data():
    x = pd.DataFrame({
        "stint_baseline": [90.0] * 8,
        "tyre_age": np.arange(8, dtype=float),
        "lap_time_lag_1": 90 + np.arange(8) * 0.1,
        "lap_time_lag_2": 90 + np.arange(8) * 0.1 - 0.1,
        "lap_time_lag_3": 90 + np.arange(8) * 0.1 - 0.2,
        "circuit_id": ["A", "B"] * 4,
    })
    y = np.column_stack([np.arange(8) * 0.1 + step for step in (0.1, 0.2)])
    return x, y


def test_baseline_forecast_shapes_and_ordering():
    x, y = sample_data()
    for model in (PersistenceModel(2), MovingAverageModel(2), StintLinearModel(2)):
        model.fit(x, y)
        prediction = model.predict(x)
        assert prediction.shape == (len(x), 2, 3)
        assert np.all(prediction[..., 0] <= prediction[..., 1])
        assert np.all(prediction[..., 1] <= prediction[..., 2])


def test_metrics_and_splits_are_race_grouped():
    result = regression_metrics(np.array([1.0, 2.0]), np.array([[0.0, 1.0, 2.0], [1.0, 2.0, 3.0]]))
    assert result["mae"] == 0.0
    meta = pd.DataFrame({"race_id": [1, 1, 2, 2, 3, 3]})
    splits = list(grouped_race_splits(meta))
    assert len(splits) == 3
    for train, test, _ in splits:
        assert set(meta.iloc[train].race_id).isdisjoint(set(meta.iloc[test].race_id))
    temporal = temporal_split(meta)
    assert temporal is not None
    assert max(meta.iloc[temporal[0]].race_id) < min(meta.iloc[temporal[1]].race_id)


def test_race_bootstrap_is_deterministic():
    truth = np.array([1.0, 2.0, 3.0, 4.0])
    model = np.array([1.1, 2.1, 3.1, 4.1])
    baseline = np.array([2.0, 3.0, 4.0, 5.0])
    races = np.array([1, 1, 2, 2])
    a = paired_race_bootstrap(truth, model, baseline, races, repetitions=100, seed=5)
    b = paired_race_bootstrap(truth, model, baseline, races, repetitions=100, seed=5)
    assert a == b
    assert a["mae_difference"] < 0
