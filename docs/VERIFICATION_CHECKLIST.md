# Local verification checklist

The real-data numbers currently in README are user-reported results from the pre-conformal-calibration evaluation. The newer calibrator, strategy endpoint, lifespan handler, and ONNX verifier have not been run in the user's Windows environment yet. No results are claimed for them until you run these checks.

1. Confirm Python 3.11 or 3.12; use the repository's existing virtual environment.
2. Run `python -m ruff check src tests scripts`.
3. Run offline tests: `python -m pytest -q`.
4. Run `python scripts/ci_gate.py`; record the synthetic-only result separately from real F1 claims.
5. Run the calibrated real evaluation to a new report path: `python scripts/evaluate.py --year 2024 --horizons 1 3 5 --models persistence moving_average stint_linear ridge hist_gradient_boosting gru --output eval/report_real_calibrated.json`.
6. Confirm `eval/report_real_calibrated.json` has `status: completed`; inspect per-fold `interval_calibration`, grouped-CV and temporal-holdout coverage, MAE, widths, control slices, and bootstrap CIs.
7. Verify that calibration races are disjoint from both model-fit and outer test races. Small folds may report raw intervals when there are too few calibration races; see the report notes.
8. Train the calibrated serving candidate: `python scripts/train.py --year 2024 --horizon 5 --model persistence --calibrate-intervals`. Inspect `artifacts/training_summary.json` for fit/calibration race counts and margins. Do not present calibration fit-set coverage as held-out coverage.
9. Set `LAPCAST_MODEL_PATH=artifacts/calibrated/persistence.pkl`, restart the API, and check `/health`. Open `/` and use the manual sample inputs, then try the OpenF1 season/session/driver importer (with network for first fetch; test cache use and refresh separately). Verify the model/calibration badge, forecast chart, JSON download, `/docs`, `/forecast`, and `/strategy`. For `/strategy`, use explicit assumptions and label output scenario-only.
10. Run ONNX tests: `python -m pytest tests/test_onnx.py -q`.
11. Verify the saved GRU artifact with `python scripts/verify_onnx.py artifacts/gru.pt`. This is separate from the generated-model unit test.
12. Benchmark the selected estimator and record hardware, p50/p95, and artifact size. This script measures model inference only, not HTTP latency.
13. Inspect local OpenF1 records for all five endpoints. A clean sessions-response schema check does not establish that laps/stints/weather/race-control fields are present or semantically correct.
14. Fill the write-up and resume docs only with measured values. Label synthetic metrics and report negative real-data model comparisons honestly.
15. Do not claim operational F1 advantage or calibrated uncertainty without live-quality telemetry, race-disjoint validation, and a decision-level strategy backtest.
