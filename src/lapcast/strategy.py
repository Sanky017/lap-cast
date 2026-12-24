"""Transparent pit-window scenario calculator built on LapCast pace forecasts."""

from __future__ import annotations

import numpy as np

RISK_INDEX = {"p10": 0, "p50": 1, "p90": 2}


def simulate_pit_window(
    lap_forecasts: np.ndarray,
    stint_baseline_seconds: float,
    pit_loss_seconds: float,
    fresh_tyre_delta_seconds: float,
    fresh_tyre_degradation_seconds_per_lap: float = 0.05,
    risk_quantile: str = "p50",
) -> dict:
    """Compare illustrative pit-after choices over the provided forecast horizon.

    `lap_forecasts` contains absolute lap-time quantiles (H, 3). For a pit after
    `k` forecast laps, the first k laps use the model's current-stint forecast;
    the remaining laps use the explicit fresh-tyre scenario parameters. The pit
    loss is added once. A no-stop option is included.

    This is a scenario calculator, not an F1 strategy optimizer: it assumes one
    stop at most, treats the supplied pit loss and new-tyre pace/degradation as
    known constants, assumes forecast-lap costs can be summed, and ignores
    traffic, rival strategy, overtaking, fuel, weather evolution, safety-car
    probabilities, compound tradeoffs, and events beyond the supplied horizon.
    """
    forecasts = np.asarray(lap_forecasts, dtype=float)
    if forecasts.ndim != 2 or forecasts.shape[1] != 3 or forecasts.shape[0] < 1:
        raise ValueError("lap_forecasts must have shape (horizon, 3)")
    scenario_values = np.asarray(
        [
            stint_baseline_seconds,
            pit_loss_seconds,
            fresh_tyre_delta_seconds,
            fresh_tyre_degradation_seconds_per_lap,
        ],
        dtype=float,
    )
    if not np.isfinite(forecasts).all() or not np.isfinite(scenario_values).all():
        raise ValueError("Forecasts and scenario assumptions must be finite")
    if np.any(forecasts[:, 0] > forecasts[:, 1]) or np.any(forecasts[:, 1] > forecasts[:, 2]):
        raise ValueError("Each forecast row must be ordered p10 <= p50 <= p90")
    if stint_baseline_seconds <= 0 or pit_loss_seconds < 0:
        raise ValueError("baseline must be positive and pit loss cannot be negative")
    if fresh_tyre_degradation_seconds_per_lap < 0:
        raise ValueError("fresh-tyre degradation cannot be negative")
    if risk_quantile not in RISK_INDEX:
        raise ValueError("risk_quantile must be p10, p50, or p90")

    horizon = len(forecasts)
    options = []
    for pit_after in range(horizon):
        old_tyre_cost = forecasts[:pit_after].sum(axis=0) if pit_after else np.zeros(3)
        fresh_count = horizon - pit_after
        fresh_lap_times = (
            stint_baseline_seconds
            + fresh_tyre_delta_seconds
            + fresh_tyre_degradation_seconds_per_lap * np.arange(fresh_count)
        )
        fresh_cost = float(fresh_lap_times.sum())
        total = old_tyre_cost + pit_loss_seconds + fresh_cost
        options.append(
            {
                "action": "pit_now" if pit_after == 0 else f"pit_after_{pit_after}_laps",
                "pit_after_laps": pit_after,
                "total_time_quantiles_seconds": {
                    "p10": float(total[0]),
                    "p50": float(total[1]),
                    "p90": float(total[2]),
                },
                "decision_score_seconds": float(total[RISK_INDEX[risk_quantile]]),
            }
        )

    no_stop = forecasts.sum(axis=0)
    options.append(
        {
            "action": "no_stop_within_horizon",
            "pit_after_laps": None,
            "total_time_quantiles_seconds": {
                "p10": float(no_stop[0]),
                "p50": float(no_stop[1]),
                "p90": float(no_stop[2]),
            },
            "decision_score_seconds": float(no_stop[RISK_INDEX[risk_quantile]]),
        }
    )
    best = min(options, key=lambda item: item["decision_score_seconds"])
    return {
        "recommended_scenario": best["action"],
        "risk_quantile_used": risk_quantile,
        "scenarios": options,
        "scenario_only": True,
        "assumptions": [
            "User-supplied pit-loss and fresh-tyre pace/degradation are scenario constants, not learned from data.",
            "This comparison only sums forecast-horizon lap times; it is not a full race or strategy simulation.",
            "Forecast uncertainty is not assumed calibrated; use the reported coverage limitations.",
        ],
    }
