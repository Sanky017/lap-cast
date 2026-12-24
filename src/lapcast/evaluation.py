"""Evaluation metrics, race bootstrap, and race-respecting split helpers."""

from __future__ import annotations

import numpy as np
import pandas as pd


def regression_metrics(y_true: np.ndarray, quantiles: np.ndarray) -> dict[str, float | None]:
    """Metrics for one horizon; coverage is for the nominal 80% p10-p90 interval."""
    truth = np.asarray(y_true, dtype=float).reshape(-1)
    pred = np.asarray(quantiles, dtype=float).reshape(-1, 3)
    valid = np.isfinite(truth) & np.isfinite(pred).all(axis=1)
    truth, pred = truth[valid], pred[valid]
    if len(truth) == 0:
        return {"n": 0, "mae": None, "rmse": None, "coverage_80": None, "width_80": None}
    error = truth - pred[:, 1]
    return {
        "n": int(len(truth)),
        "mae": float(np.mean(np.abs(error))),
        "rmse": float(np.sqrt(np.mean(error**2))),
        "coverage_80": float(np.mean((truth >= pred[:, 0]) & (truth <= pred[:, 2]))),
        "width_80": float(np.mean(pred[:, 2] - pred[:, 0])),
    }


def _ordered_race_ids(meta: pd.DataFrame) -> list[str]:
    values = meta["race_id"].astype(str).unique().tolist()
    if "race_date" in meta:
        dates = meta.assign(_race_id=meta["race_id"].astype(str)).groupby("_race_id")["race_date"].first()
        parsed = pd.to_datetime(dates, utc=True, errors="coerce")
        if parsed.notna().all():
            return parsed.sort_values().index.tolist()
    numeric = pd.to_numeric(pd.Series(values), errors="coerce")
    if numeric.notna().all():
        return [value for _, value in sorted(zip(numeric.tolist(), values, strict=True))]
    return sorted(values)


def grouped_race_splits(meta: pd.DataFrame):
    """Yield leave-one-race-out index splits; no row-level random splitting."""
    race_ids = _ordered_race_ids(meta)
    for race_id in race_ids:
        test = np.flatnonzero(meta["race_id"].astype(str).to_numpy() == race_id)
        train = np.flatnonzero(meta["race_id"].astype(str).to_numpy() != race_id)
        if len(train) and len(test):
            yield train, test, race_id


def temporal_split(meta: pd.DataFrame, train_fraction: float = 0.7):
    """Train on earlier race IDs and test on later race IDs."""
    race_ids = _ordered_race_ids(meta)
    if len(race_ids) < 2:
        return None
    split_at = min(max(1, int(len(race_ids) * train_fraction)), len(race_ids) - 1)
    train_ids, test_ids = set(race_ids[:split_at]), set(race_ids[split_at:])
    race_values = meta["race_id"].astype(str).to_numpy()
    train = np.flatnonzero(np.isin(race_values, list(train_ids)))
    test = np.flatnonzero(np.isin(race_values, list(test_ids)))
    return train, test, sorted(train_ids), sorted(test_ids)


def paired_race_bootstrap(
    truth: np.ndarray,
    model_prediction: np.ndarray,
    baseline_prediction: np.ndarray,
    race_ids: np.ndarray,
    repetitions: int = 2000,
    seed: int = 42,
) -> dict[str, float | int | None]:
    """Bootstrap paired MAE differences by race; negative favors the model."""
    truth = np.asarray(truth, dtype=float).reshape(-1)
    model_prediction = np.asarray(model_prediction, dtype=float).reshape(-1)
    baseline_prediction = np.asarray(baseline_prediction, dtype=float).reshape(-1)
    race_ids = np.asarray(race_ids).astype(str)
    valid = np.isfinite(truth) & np.isfinite(model_prediction) & np.isfinite(baseline_prediction)
    truth, model_prediction, baseline_prediction, race_ids = (
        value[valid] for value in (truth, model_prediction, baseline_prediction, race_ids)
    )
    groups = np.unique(race_ids)
    if len(groups) == 0:
        return {"n_races": 0, "mae_difference": None, "ci95_low": None, "ci95_high": None}
    difference = np.abs(truth - model_prediction) - np.abs(truth - baseline_prediction)
    per_race = {race: difference[race_ids == race].mean() for race in groups}
    values = np.asarray(list(per_race.values()), dtype=float)
    rng = np.random.default_rng(seed)
    samples = rng.choice(values, size=(repetitions, len(values)), replace=True).mean(axis=1)
    return {
        "n_races": int(len(groups)),
        "mae_difference": float(values.mean()),
        "ci95_low": float(np.quantile(samples, 0.025)),
        "ci95_high": float(np.quantile(samples, 0.975)),
    }
