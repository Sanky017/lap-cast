from __future__ import annotations

import numpy as np
import pandas as pd

from lapcast.models.classical import HistGradientBoostingModel, RidgeModel


def test_classical_models_fit_without_torch():
    rng = np.random.default_rng(7)
    x = pd.DataFrame({
        "tyre_age": rng.uniform(0, 20, 80),
        "stint_baseline": np.full(80, 90.0),
        "lap_time_lag_1": rng.normal(91, 0.2, 80),
        "lap_time_lag_2": rng.normal(90.9, 0.2, 80),
        "compound_soft": np.zeros(80),
        "circuit_id": ["A", "B"] * 40,
    })
    x.loc[0, "lap_time_lag_1"] = np.nan
    y = np.column_stack([0.03 * x["tyre_age"].to_numpy() + 0.1, 0.05 * x["tyre_age"].to_numpy() + 0.2])
    for model in (RidgeModel(horizon=2), HistGradientBoostingModel(horizon=2, max_iter=15)):
        model.fit(x, y)
        prediction = model.predict(x.iloc[:5])
        assert prediction.shape == (5, 2, 3)
        assert np.isfinite(prediction).all()
