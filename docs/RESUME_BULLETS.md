- Built LapCast, a CPU-oriented probabilistic Formula 1 lap-time forecasting pipeline evaluated on {RACE_COUNT} races, reporting {MAE_SECONDS} s MAE at horizon {HORIZON_LAPS} with race-grouped and chronological evaluation.
- Compared past-only baselines, ridge, histogram gradient boosting, and recurrent/convolutional/Transformer quantile models; best validated model achieved {MAE_CHANGE_PERCENT}% MAE change versus the selected baseline, with paired race-bootstrap 95% CI [{CI95_LOW_SECONDS}, {CI95_HIGH_SECONDS}] s.
- Deployed a FastAPI forecast endpoint with p10/p50/p90 outputs at {LATENCY_P50_MS} ms p50 / {LATENCY_P95_MS} ms p95 on your measured target hardware, with ONNX parity tested to {ONNX_MAX_ABS_ERROR} maximum absolute error.

Replace each numeric brace only with a locally measured value. Remove claims not supported by your run. Label synthetic experiments as synthetic and do not present their metrics as real F1 results.
