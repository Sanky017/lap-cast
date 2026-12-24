from __future__ import annotations

import numpy as np
import pytest

from lapcast.calibration import RaceConformalCalibrator
from lapcast.strategy import simulate_pit_window


def test_race_conformal_calibrator_widens_intervals_without_moving_median():
    races = np.repeat(np.arange(8), 10)
    truth = np.repeat(np.arange(8, dtype=float), 10)
    raw = np.zeros((len(truth), 2, 3), dtype=float)
    raw[:, :, 0] = -0.2
    raw[:, :, 1] = 0.0
    raw[:, :, 2] = 0.2
    calibrator = RaceConformalCalibrator(target_coverage=0.8).fit(
        np.column_stack([truth, truth]), raw, races
    )
    calibrated = calibrator.transform(raw)
    assert calibrated.shape == raw.shape
    assert calibrator.margins_seconds.shape == (2,)
    assert np.all(calibrated[:, :, 0] <= raw[:, :, 0])
    assert np.all(calibrated[:, :, 1] == raw[:, :, 1])
    assert np.all(calibrated[:, :, 2] >= raw[:, :, 2])


def test_calibrator_requires_race_disjoint_groups_and_fit_before_transform():
    calibrator = RaceConformalCalibrator()
    with pytest.raises(RuntimeError):
        calibrator.transform(np.zeros((1, 1, 3)))
    with pytest.raises(ValueError, match="distinct calibration races"):
        calibrator.fit(np.zeros(3), np.zeros((3, 3)), np.array([1, 1, 2]))


def test_pit_scenario_can_choose_no_stop_or_early_stop():
    expensive_stop = simulate_pit_window(
        np.array([[91.0, 91.1, 91.2], [91.1, 91.2, 91.3]]),
        stint_baseline_seconds=90.0,
        pit_loss_seconds=30.0,
        fresh_tyre_delta_seconds=-0.5,
    )
    assert expensive_stop["recommended_scenario"] == "no_stop_within_horizon"
    cheap_stop = simulate_pit_window(
        np.array([[94.0, 94.1, 94.2], [94.0, 94.1, 94.2]]),
        stint_baseline_seconds=90.0,
        pit_loss_seconds=1.0,
        fresh_tyre_delta_seconds=-1.0,
    )
    assert cheap_stop["recommended_scenario"] == "pit_now"
    assert cheap_stop["scenario_only"] is True
