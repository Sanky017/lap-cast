# LapCast model card — served persistence model

## Model description

LapCast forecasts Formula 1 lap times as a delta from the driver's observed stint-start
baseline, returning p10/p50/p90 quantiles in seconds for the next 1, 3, or 5 laps. The
served model is a **persistence** estimator: the point forecast repeats the last observed
pace delta, and the quantile band comes from residual offsets fitted on training races,
widened by race-disjoint conformal calibration.

This is an independent educational project. It is not affiliated with, endorsed by, or
connected to Formula 1, the FIA, or any team, and it is not an operational strategy tool.

## Shipped artifact versus evaluated candidates

These are two different things and should not be conflated:

| | Shipped artifact | Evaluation report |
|---|---|---|
| Path | `deploy/artifacts/persistence.pkl` | `eval/report_real_core.json` |
| Scope | 24 OpenF1 2024 race sessions (subset) | 24 race groups, full harness |
| Purpose | serves the live demo | compares model families |
| Calibration | race-disjoint, 4 calibration races | **pre-calibration** |

The numbers in the README's results table come from the evaluation report, not from
re-running the shipped artifact. The shipped artifact exists so the demo serves a trained
model rather than the uncalibrated fallback.

## Training data

- Source: public OpenF1 API, 2024 race sessions only. No synthetic data.
- Sessions fetched: 24. Race groups producing examples: 20.
- Fit: 16 races, 11,161 rows. Calibration: 4 races, 3,522 rows.
- Target horizon: 5 laps. `training_data_is_synthetic: false`.

Provenance is recorded in `deploy/artifacts/training_summary.json`.

Cleaning applied before features: safety-car / VSC / red-flag interval removal, pit-out lap
exclusion, and per-stint 107% outlier rejection. Features are causal (stint, weather,
compound, tyre age, lap-time lags) and targets are future laps, so no future information
leaks into a prediction.

## Evaluation

Metrics below are from `eval/report_real_core.json` — leave-one-race-out grouped CV and a
chronological temporal holdout. MAE in seconds, lower is better.

| Model | H=1 grouped / holdout | H=3 grouped / holdout | H=5 grouped / holdout |
|---|---:|---:|---:|
| Persistence | 1.347 / 1.727 | 2.029 / 2.807 | 2.242 / 3.049 |
| Hist. gradient boosting | 2.983 / 4.417 | 2.969 / 4.391 | 2.954 / 4.315 |
| GRU | 5.570 / 6.701 | 5.719 / 7.498 | 6.432 / 8.665 |

Persistence was the strongest candidate in this run. The GRU's paired race-bootstrap
difference versus persistence was positive at all nine horizon-step comparisons; at H=1 it
was **+4.441 s, 95% CI [+2.653, +6.430] s**. This is reported as a negative result for the
neural model, not tuned away.

## Interval calibration

Persistence was fitted with `RaceConformalCalibrator` (target coverage 0.8) using 4
race-disjoint calibration races. Resulting margins, in seconds per step:
`[0.055, 0.019, 0.0, 0.0, 0.0]`.

Earlier pre-conformal coverage for persistence was **76.6–77.7%** (grouped CV) and
**76.7–78.5%** (temporal holdout) against an 80% target. Do not describe these intervals as
achieving calibrated coverage; the shipped margins are small and derived from four races.

## Performance and footprint

- Serialized shipped artifact: **743 bytes**.
- Estimator inference, earlier 443-byte uncalibrated artifact: **2.042 ms p50 / 2.395 ms p95**
  over 300 local calls, CPU-only, Intel Celeron N4000, Windows 10, Python 3.11.9.
- That figure is model inference only — it excludes HTTP, request parsing, and network.

## Limitations and risks

- OpenF1 coverage begins in **2023**; earlier seasons are unavailable through this pipeline.
- The model is trained on 2024 regulations and a subset of races; it does not generalise
  across regulation changes or track-specific behaviour without retraining.
- Pit-window output combines forecast quantiles with **user-supplied** pit-loss and
  fresh-tyre assumptions. Those constants are not learned from data, and the result is a
  scenario comparison, not a recommendation.
- Race-control lap mapping, weather alignment, and tyre-age estimates are all sources of
  error carried from the source data.
- Intervals are empirically calibrated on a small number of races, not guaranteed under
  season or domain shift.

## Reproduction

```cmd
python scripts/train.py --year 2024 --horizon 5 --model persistence --calibrate-intervals
python scripts/evaluate.py --year 2024 --horizons 1 3 5 --models persistence hist_gradient_boosting gru --output eval/report_real_calibrated.json
```

The deployable service (entrypoint, pinned requirements, artifact) is in `deploy/`.
