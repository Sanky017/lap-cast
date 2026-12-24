"""Deterministic synthetic deep-vs-persistence CI acceptance gate."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from lapcast.models.baselines import PersistenceModel


def make_gate_data(seed: int = 42, rows: int = 2400):
    rng = np.random.default_rng(seed)
    age = rng.uniform(1.0, 30.0, size=rows)
    baseline = np.full(rows, 90.0)
    observed = 0.05 * age + 0.001 * age**2 + rng.normal(0, 0.025, size=rows)
    x = pd.DataFrame({
        "tyre_age": age,
        "stint_baseline": baseline,
        "lap_time_lag_1": baseline + observed,
        "lap_time_lag_2": baseline + 0.05 * (age - 1) + 0.001 * (age - 1) ** 2,
        "lap_time_lag_3": baseline + 0.05 * (age - 2) + 0.001 * (age - 2) ** 2,
        "compound_medium": np.ones(rows),
        "circuit_id": np.where(np.arange(rows) % 2 == 0, "A", "B"),
    })
    targets = np.column_stack([
        0.05 * (age + step) + 0.001 * (age + step) ** 2 + rng.normal(0, 0.025, size=rows)
        for step in (1, 2, 3)
    ]).astype(np.float32)
    # Deterministic grouped split: race ids, not shuffled rows, define train/test.
    race_id = np.arange(rows) % 8
    train = np.flatnonzero(race_id < 6)
    test = np.flatnonzero(race_id >= 6)
    return x.iloc[train].reset_index(drop=True), targets[train], x.iloc[test].reset_index(drop=True), targets[test]


def main():
    thresholds = json.loads(Path("eval/thresholds.json").read_text(encoding="utf-8"))
    criteria = thresholds["synthetic_deep_gate"]
    x_train, y_train, x_test, y_test = make_gate_data(seed=criteria["seed"])
    baseline = PersistenceModel(horizon=y_train.shape[1]).fit(x_train, y_train)
    baseline_prediction = baseline.predict(x_test)[:, :, 1]
    baseline_mae = float(np.mean(np.abs(y_test - baseline_prediction)))
    try:
        from lapcast.models.deep import DeepQuantileModel
    except ImportError as exc:
        raise SystemExit("Install the optional deep-learning extra: python -m pip install -e .[dl]") from exc
    deep = DeepQuantileModel(
        architecture=criteria["model"], horizon=y_train.shape[1], epochs=45,
        hidden=24, batch_size=128, learning_rate=0.002, seed=criteria["seed"],
    ).fit(x_train, y_train)
    deep_prediction = deep.predict(x_test)[:, :, 1]
    deep_mae = float(np.mean(np.abs(y_test - deep_prediction)))
    ratio = deep_mae / max(baseline_mae, 1e-12)
    print(json.dumps({"synthetic": True, "persistence_mae": baseline_mae, "deep_mae": deep_mae, "ratio": ratio}, indent=2))
    if len(x_test) < criteria["minimum_test_rows"] or ratio >= criteria["max_mae_ratio_to_persistence"]:
        raise SystemExit("Synthetic CI gate failed: deep model did not beat persistence by the configured threshold.")


if __name__ == "__main__":
    main()
