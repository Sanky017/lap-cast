"""Causal feature construction and stint-start-baseline targets."""

from __future__ import annotations

from typing import Iterable

import numpy as np
import pandas as pd

DEFAULT_COMPOUNDS = ("SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET")


def build_features(
    clean_laps: pd.DataFrame,
    lag_count: int = 5,
    compounds: Iterable[str] = DEFAULT_COMPOUNDS,
) -> tuple[pd.DataFrame, pd.Series]:
    """Build causal, per-driver lap features and target delta from stint baseline.

    Each lag is shifted within driver/stint; no current or future lap time is used.
    The baseline is the first observed clean lap of each driver/stint, so it is
    available only after that lap has been completed.
    """
    if clean_laps.empty:
        return pd.DataFrame(), pd.Series(dtype=float, name="target_delta")
    data = clean_laps.copy()
    for field in ("driver_number", "stint_number", "lap_number"):
        if field not in data:
            data[field] = "unknown" if field != "lap_number" else np.arange(len(data))
    data["lap_number"] = pd.to_numeric(data["lap_number"], errors="coerce")
    data["lap_duration"] = pd.to_numeric(data["lap_duration"], errors="coerce")
    data = data.dropna(subset=["lap_duration", "lap_number"]).copy()
    group = ["driver_number", "stint_number"]
    data = data.sort_values([*group, "lap_number"]).reset_index(drop=True)
    data["baseline"] = data.groupby(group, dropna=False)["lap_duration"].transform("first")
    y = (data["lap_duration"] - data["baseline"]).rename("target_delta")

    features = pd.DataFrame(index=data.index)
    numeric_defaults = {
        "tyre_age": 0.0,
        "stint_number": 1.0,
        "lap_number": 0.0,
        "stint_baseline": 0.0,
        "laps_remaining_proxy": 0.0,
        "track_temperature": 0.0,
        "air_temperature": 0.0,
        "rainfall": 0.0,
    }
    for field, default in numeric_defaults.items():
        if field == "stint_baseline":
            values = data["baseline"]
        else:
            values = pd.to_numeric(data[field], errors="coerce") if field in data else pd.Series(default, index=data.index)
        features[field] = values.fillna(default).astype(float)
    for compound in compounds:
        features[f"compound_{compound.lower()}"] = (
            data.get("compound", pd.Series("UNKNOWN", index=data.index))
            .astype(str).str.upper().eq(compound).astype(float)
        )
    for lag in range(1, max(1, lag_count) + 1):
        features[f"lap_time_lag_{lag}"] = data.groupby(group, dropna=False)["lap_duration"].shift(lag)
    features["circuit_id"] = data.get("circuit_id", pd.Series("unknown", index=data.index)).astype(str)
    # Keep rows with unavailable early lags; train-time imputation is fitted on training rows.
    features = features.replace([np.inf, -np.inf], np.nan)
    features.attrs["row_index"] = data.index.tolist()
    return features, y.reset_index(drop=True)
