"""Build race-grouped, multi-step supervised examples from cleaned lap tables."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from lapcast.cleaning import clean_session
from lapcast.features import build_features


def make_examples(
    races: list[dict[str, Any]],
    horizon: int = 5,
    lag_count: int = 5,
    include_control: bool = False,
) -> tuple[pd.DataFrame, np.ndarray, pd.DataFrame]:
    """Return X, future target matrix, and row metadata for already fetched races.

    Each race dict has `session`, `laps`, `stints`, `weather`, `race_control`.
    Future targets are shifted within driver and stint, preventing cross-stint targets.
    SC/VSC/red-flag rows are excluded from training examples, but their presence is
    marked in metadata for evaluation reporting when retained by the source table.
    """
    x_parts: list[pd.DataFrame] = []
    y_parts: list[np.ndarray] = []
    meta_parts: list[pd.DataFrame] = []
    for race in races:
        clean = clean_session(
            race.get("laps", []),
            race.get("stints", []),
            race.get("weather", []),
            race.get("race_control", []),
            race.get("session", {}),
            exclude_control=not include_control,
        )
        if clean.empty:
            continue
        x, _ = build_features(clean, lag_count=lag_count)
        clean = clean.sort_values(["driver_number", "stint_number", "lap_number"]).reset_index(drop=True)
        # Forecast origin is after the current completed lap. Shift the available
        # history so lag_1 is the just-completed lap, lag_2 the lap before it, etc.
        grouped = clean.groupby(["driver_number", "stint_number"], dropna=False)["lap_duration"]
        for lag in range(1, max(1, lag_count) + 1):
            x[f"lap_time_lag_{lag}"] = grouped.shift(lag - 1).to_numpy()
        future_targets = pd.concat(
            [grouped.shift(-(step + 1)).rename(f"h{step + 1}") for step in range(horizon)],
            axis=1,
        )
        stint_baseline = clean.groupby(["driver_number", "stint_number"], dropna=False)["lap_duration"].transform("first")
        future_delta = future_targets.sub(stint_baseline, axis=0).to_numpy(dtype=float)
        control_flag = clean.get("safety_control_lap", pd.Series(False, index=clean.index)).astype(bool)
        control_grouped = clean.assign(_control=control_flag).groupby(
            ["driver_number", "stint_number"], dropna=False
        )["_control"]
        future_control = np.column_stack(
            [
                control_grouped.shift(-(step + 1))
                .astype("boolean")
                .fillna(False)
                .to_numpy(dtype=bool)
                for step in range(horizon)
            ]
        )
        valid = np.isfinite(future_delta).all(axis=1)
        x = x.loc[valid].reset_index(drop=True)
        future_delta = future_delta[valid]
        future_control = future_control[valid]
        clean = clean.loc[valid].reset_index(drop=True)
        if x.empty:
            continue
        meta = pd.DataFrame({
            "race_id": race.get("session", {}).get("meeting_key", race.get("session", {}).get("session_key", "unknown")),
            "session_key": race.get("session", {}).get("session_key", "unknown"),
            "race_date": race.get("session", {}).get("date_start", ""),
            "driver_number": clean["driver_number"].astype(str),
            "stint_number": clean["stint_number"],
            "lap_number": clean["lap_number"],
            "compound": clean.get("compound", pd.Series("UNKNOWN", index=clean.index)).astype(str),
            "safety_control_lap": clean.get("safety_control_lap", pd.Series(False, index=clean.index)).astype(bool),
            "is_synthetic": bool(race.get("is_synthetic", False)),
        })
        for step in range(horizon):
            meta[f"target_safety_control_h{step + 1}"] = future_control[:, step]
        meta["target_contains_control"] = future_control.any(axis=1)
        # Baseline is computed from each driver's observed stint-start lap.
        x_parts.append(x)
        y_parts.append(future_delta.astype(np.float32))
        meta_parts.append(meta)

    if not x_parts:
        return pd.DataFrame(), np.empty((0, horizon), dtype=np.float32), pd.DataFrame()
    return (
        pd.concat(x_parts, ignore_index=True),
        np.concatenate(y_parts, axis=0),
        pd.concat(meta_parts, ignore_index=True),
    )
