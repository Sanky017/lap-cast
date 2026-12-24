---
language:
  - en
tags:
  - time-series-forecasting
  - motorsport
  - pytorch
license: apache-2.0
---

# LapCast {MODEL_NAME}

## Model description
LapCast predicts lap-time deltas from a driver's observed stint baseline for horizons {HORIZON_LIST}, providing p10/p50/p90 quantile estimates.

## Intended use
Portfolio, research, and educational demonstrations. Not for race strategy or safety-critical use. Uncertainty intervals require local calibration assessment.

## Training data
{DATA_SOURCE_AND_DATE_RANGE}. State clearly whether these are synthetic fixtures, OpenF1 records, or a mixture. Do not describe synthetic records as real telemetry.

## Evaluation
- Split method: leave-one-race-out plus chronological temporal holdout.
- MAE / RMSE: {MEASURED_METRICS}
- Interval coverage / width: {MEASURED_INTERVAL_METRICS}
- Deep model comparison with gradient boosting: {MEASURED_COMPARISON}
- Hardware, latency, artifact size: {MEASURED_OPS}

## Limitations and risks
OpenF1 field completeness, race-control lap mapping, weather alignment, tyre age estimates, pit-in indicators, and changing regulations can limit validity. This model is not an official Formula 1 product and must not be treated as an operational recommendation.

## Reproduction
{REPRODUCTION_COMMANDS}
