# LapCast: portfolio project write-up

## Summary

LapCast forecasts the next **{HORIZON_LAPS}** lap-time deltas and reports p10/p50/p90 estimates. Fill the numeric braces only from local evaluation artifacts. Clearly label whether the evaluation uses synthetic fixtures or OpenF1 records; synthetic scores are not real F1 performance evidence.

## Dataset and evaluation setup

Describe the source, selected race sessions, date range, cleaning decisions, API schema issues, and synthetic/real status in prose. The evaluation protocol is leave-one-race-out plus a chronological holdout with earlier races used for training and later races for testing.

## Held-out results

| Model | Horizon | MAE (s) | RMSE (s) | p10–p90 coverage | Mean interval width (s) |
|---|---:|---:|---:|---:|---:|
| __________________ | {HORIZON_LAPS} | {MAE_SECONDS} | {RMSE_SECONDS} | {COVERAGE_FRACTION} | {INTERVAL_WIDTH_SECONDS} |

- Paired race-bootstrap MAE difference versus selected baseline: **{MAE_DIFFERENCE_SECONDS} s**, 95% CI **[{CI95_LOW_SECONDS}, {CI95_HIGH_SECONDS}] s**.
- Latency on the named hardware: **{LATENCY_P50_MS} ms p50**, **{LATENCY_P95_MS} ms p95**.
- Model artifact size: **{MODEL_SIZE_BYTES} bytes**.

## Error analysis

Discuss the strongest baseline, whether the deep model actually beat gradient boosting, compound-specific results, control-lap slices, feature ablations (weather/lags/tyre age), and likely failure modes. Cite held-out race evidence; do not assume deep learning wins.

## Reproducibility

Record the exact commands, configuration, machine details, data source, and commit used to generate the report. Keep the generated report with the project artifacts.
