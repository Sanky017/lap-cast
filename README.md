# LapCast

[![LapCast CI](https://github.com/Sanky017/lap-cast/actions/workflows/ci.yml/badge.svg)](https://github.com/Sanky017/lap-cast/actions/workflows/ci.yml)

LapCast is a CPU-oriented Formula 1 lap-time forecasting portfolio project. It combines an OpenF1 data pipeline, leakage-aware race-grouped evaluation, classical baselines, gradient boosting, and optional PyTorch quantile models. Forecasts return p10/p50/p90 estimates for the next 1, 3, or 5 laps, in seconds, relative to the driver's stint-start baseline.

![LapCast dashboard: Yas Marina session imported, three-lap forecast with p10-p90 band](docs/dashboard-live.png)

## Live demo

- App: <https://lapcast.embarko.app> (dashboard at `/`, API reference at `/docs`)
- The deployed artifact was trained in this repository against 24 real OpenF1 2024 race sessions
  with race-disjoint interval calibration on 4 held-out calibration races; provenance is in
  `deploy/artifacts/training_summary.json`.
- The served model is a trained persistence model, not the uncalibrated fallback.

This is an independent educational project, not an official Formula 1 product. Synthetic metrics below are explicitly labelled and must not be interpreted as real racing performance.

## Results from the local 2024 OpenF1 run

The user-reported initial targeted report is `eval/report_real_core.json`. It covers **24 race groups** and evaluates persistence, moving average, per-stint linear, ridge, histogram gradient boosting, and GRU, plus weather/lag/tyre-age ablations for gradient boosting. It does not contain real-data evaluations for LSTM, TCN, or Transformer; those architectures are implemented and were included in synthetic evaluation. These original reported interval-coverage results were produced before race-disjoint conformal calibration was added to the evaluation harness. Rerun evaluation to obtain calibrated-interval results; do not present the old coverage as calibrated.

The table shows MAE in seconds for the named forecast step. Metrics are reported separately for leave-one-race-out grouped CV and the later-race temporal holdout. These are the previously user-reported, pre-conformal-calibration results; the new calibration-aware evaluator must be run to generate a current calibrated coverage report.

| Model | H=1, step 1 grouped / temporal | H=3, step 3 grouped / temporal | H=5, step 5 grouped / temporal |
|---|---:|---:|---:|
| Persistence | 1.347 / 1.727 | 2.029 / 2.807 | 2.242 / 3.049 |
| HistGradientBoosting | 2.983 / 4.417 | 2.969 / 4.391 | 2.954 / 4.315 |
| GRU | 5.570 / 6.701 | 5.719 / 7.498 | 6.432 / 8.665 |

**Interpretation:** persistence was the strongest of these candidates in this run. Gradient boosting beat the GRU, but did not beat persistence. The GRU's paired race-bootstrap MAE difference versus persistence was positive at all nine horizon-step comparisons; for H=1, the difference was **+4.441 s**, with a **95% CI of [+2.653, +6.430] s**. Treat the GRU result as a negative real-data finding, not a neural-network win.

### Interval coverage

The nominal p10–p90 interval aims for 80% coverage. Persistence coverage ranged from **76.6% to 77.7%** in grouped CV and **76.7% to 78.5%** in the temporal holdout. It was closest to target, but remained below 80%. Gradient boosting coverage ranged from **44.0% to 47.9%** grouped and **21.0% to 31.7%** temporal. GRU coverage ranged from **10.6% to 24.3%** grouped and **10.9% to 20.6%** temporal. These results are evidence that the latter intervals are poorly calibrated; do not claim calibrated uncertainty.

### Synthetic CI gate (not real F1 evidence)

The deterministic synthetic gate reported persistence MAE **0.03937**, GRU MAE **0.02262**, and a GRU/persistence ratio of **0.57460**, passing the configured ratio threshold of 0.99. This only demonstrates performance on the known synthetic degradation task. It does not contradict the real-data result above.

### Local serving benchmark

| Item | Measured value |
|---|---:|
| Selected serving model | Persistence |
| Estimator inference p50 | 2.042 ms |
| Estimator inference p95 | 2.395 ms |
| Serialized artifact size | 443 bytes |
| Hardware | Intel Celeron N4000 CPU @ 1.10 GHz |

Latency is from 300 repeated local estimator calls. It excludes HTTP, request parsing, and network overhead; it is not end-to-end API latency. The environment reported was Windows 10, Python 3.11.9, CPU-only.

## What is implemented

- OpenF1 client for `sessions`, `laps`, `stints`, `weather`, and `race_control`, with on-disk JSON cache, polite request spacing, retry/backoff, `Retry-After`, defensive expected-field warnings, and skipped-session reporting.
- Lap cleaning for pit flags when supplied, lap-numbered SC/VSC/red-flag intervals, implausible durations, and laps beyond 107% of the driver's stint median.
- Causal stint/weather features, compound indicators, tyre age, stint/lap number, a fuel/laps-remaining proxy, circuit identity, and previous lap-time lags. Targets are future lap-time deltas from the driver's observed stint-start baseline.
- Baselines: persistence, moving average, and per-stint linear extrapolation from past laps. Classical models: ridge and `HistGradientBoostingRegressor`.
- Optional PyTorch GRU, LSTM, TCN, and small Transformer with p10/p50/p90 pinball loss.
- Leave-one-race-out CV, chronological temporal holdout, race-level paired bootstrap intervals, compound/control slices, weather/lag/tyre-age ablations, runtime and model-size reporting. The updated harness reserves later races within each training fold for race-disjoint conformal interval widening; outer test races remain untouched.
- `RaceConformalCalibrator`, which widens p10/p90 intervals using calibration races and leaves p50 unchanged. This is empirical group-aware calibration, not a guarantee under season/domain shift.
- `POST /strategy`, a transparent pit-window scenario calculator. It compares pit-after choices using forecast quantiles plus explicitly supplied pit-loss and fresh-tyre pace/degradation assumptions. It is not a full race strategy optimizer and must not be used as an operational recommendation.
- A responsive local dashboard at `/` with a public OpenF1 session/driver importer, manual-input fallback, forecast charts, model/calibration status, pit-window comparisons, and downloadable JSON reports. The data importer cleans laps and offers a cache-bypass refresh; first-time fetches need internet. API reference remains at `/docs`; FastAPI exposes `/api/sessions`, `/api/sessions/{key}/drivers`, `/forecast`, `/strategy`, and `/health`.

## Reproducibility and local verification

The measured baseline results above were reported from these local runs before the new calibration/simulator changes. The current source adds race-disjoint calibration, a pit-window scenario endpoint, a trained-artifact ONNX verifier, and warning cleanup; rerun the verification steps below before claiming those additions are validated.

- `python -m ruff check src tests scripts` — reported all checks passed.
- `python -m pytest -q -rs` after installing CPU PyTorch and ONNX dependencies — reported 13 passed.
- `python scripts/ci_gate.py` — reported the synthetic metrics above.
- `python scripts/train.py --year 2024 --horizon 5 --model gru` — saved a GRU artifact using 17,746 training rows.
- `python scripts/train.py --year 2024 --horizon 5 --model persistence` — saved the 443-byte persistence artifact.
- `python scripts/evaluate.py --year 2024 --horizons 1 3 5 --models persistence moving_average stint_linear ridge hist_gradient_boosting gru --output eval/report_real_core.json` — completed the targeted real-data evaluation.
- `python scripts/benchmark.py --model artifacts\persistence.pkl --iterations 300` — produced the local model-inference latency above.

The evaluation script uses a 10-epoch GRU configuration per CV fold; standalone `train.py` used its 35-epoch default. The reported CV comparison therefore applies to the evaluation configuration, not every possible neural training schedule. Any tuning should use race-grouped validation within training folds, not the held-out races.

## Windows CMD setup

Use Python 3.11 or 3.12 from the repository root:

```cmd
py -3.11 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -e ".[dev,serve]"
if not exist .env copy .env.example .env
```

Run lint and tests:

```cmd
python -m ruff check src tests scripts
python -m pytest -q
```

PyTorch is optional. For CPU-only deep learning and ONNX support:

```cmd
python -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install onnx==1.17.0 onnxruntime==1.20.1
```

Synthetic-only training and evaluation are offline:

```cmd
python scripts/train.py --synthetic --races 6 --horizon 5 --model gru
python scripts/evaluate.py --synthetic --races 6 --horizons 1 3 5
python scripts/ci_gate.py
```

For race-disjoint interval calibration during training, reserve later races for calibration and fit the model on earlier races. At least four calibration races are required:

```cmd
python scripts/train.py --year 2024 --horizon 5 --model persistence --calibrate-intervals
```

For race-grouped CV plus temporal holdout with inner race-disjoint calibration, use the cached OpenF1 responses:

```cmd
python scripts/evaluate.py --year 2024 --horizons 1 3 5 --models persistence moving_average stint_linear ridge hist_gradient_boosting gru --output eval/report_real_calibrated.json
```

The evaluator widens p10/p90 using calibration races inside each outer training fold; outer test races remain untouched. Review per-fold calibration details and confirm report status is `completed` before citing calibrated coverage.

OpenF1 downloads require internet on first fetch. The client caches successful endpoint responses under `data/cache/openf1`; later runs reuse them. A sessions endpoint query returned 123 records with no reported missing expected session fields. That check alone does **not** verify every field in every laps/stints/weather/race-control response. Review [`docs/API_ASSUMPTIONS.md`](docs/API_ASSUMPTIONS.md) and inspect local API records before interpreting results.

## Serving

The current locally selected model is the real-data persistence artifact. Set `.env`:

```dotenv
LAPCAST_MODEL_PATH=artifacts/persistence.pkl
```

Restart the server after changing `.env`:

```cmd
python -m uvicorn lapcast.api:app --host 0.0.0.0 --port 8000
```

Open `http://127.0.0.1:8000/` for the dashboard. Use **Import real session data** to choose an OpenF1 season/session/driver; first fetch requires internet, successful endpoint responses are cached locally, and **Fetch fresh data** bypasses the cache. The importer fills the pace form from the driver's latest clean stint. You can also enter laps manually. Choose **Generate pace forecast**, then enter pit-loss and fresh-tyre assumptions to compare scenarios. Download a JSON report from the forecast panel. The dashboard shows model/calibration status and clearly labels the fallback when no artifact is loaded. Historical-session inputs are replay scenarios, not held-out validation or live predictions. `/docs` provides the API reference; `/health` reports model status. Read [`docs/STRATEGY_SIMULATOR.md`](docs/STRATEGY_SIMULATOR.md) for scenario limitations.

## Pit-window scenario endpoint

`POST /strategy` consumes the forecast request plus assumed pit loss, fresh-tyre pace offset, and fresh-tyre degradation. It returns a ranked scenario table, not a team-ready pit recommendation. Read [`docs/STRATEGY_SIMULATOR.md`](docs/STRATEGY_SIMULATOR.md) before interpreting its output; its numbers depend on user-supplied assumptions.

## ONNX verification

Export and verify a saved deep artifact (requires `[dl]` packages):

```cmd
python scripts/export_onnx.py artifacts\\gru.pt
python scripts/verify_onnx.py artifacts\\gru.pt
```

The verifier compares the saved PyTorch artifact with ONNX Runtime at batch sizes one and four. Exporting with batch one avoids the exporter warning about tracing with a larger example batch; still treat parity as tested only for these shapes and model inputs.

## Important assumptions and limitations

- OpenF1 field names are documented assumptions, not a guarantee of API stability. See [`docs/API_ASSUMPTIONS.md`](docs/API_ASSUMPTIONS.md).
- Control intervals are mapped conservatively from race-control records with lap numbers. Events without lap numbers cannot be mapped reliably by this implementation.
- Pit-in laps are excluded only if the response supplies `is_pit_in_lap`; pit-out exclusion uses `is_pit_out_lap`.
- Training and evaluation use stint-start baselines and future deltas. Control-event, weather, fuel-proxy, and tyre-age quality depend on the source data.
- The previously reported 80% coverage figures are from the uncalibrated run. The new race-disjoint calibrator is implemented but must be rerun and inspected before making any post-calibration coverage claim; it does not protect against season/domain shift.
- The ONNX parity test passed on its generated test model. The separately trained real GRU was exported and passed ONNX model checking, but the local run did not verify PyTorch-vs-ONNX Runtime parity for that saved real checkpoint. The GRU exporter also emitted dynamic-batch tracing warnings.
- The user's earlier test output showed pandas and FastAPI deprecation warnings. The known pandas downcast and FastAPI `on_event` sources have since been updated; rerun tests to confirm. Third-party Starlette and PyTorch ONNX tracing warnings may still appear.
- No GPU is required. Runtime and results are machine/data specific; the figures in this README describe the reported local run only.

## Portfolio materials

Use the measured-number templates only after reviewing the report:

- [`docs/WRITEUP_TEMPLATE.md`](docs/WRITEUP_TEMPLATE.md)
- [`docs/RESUME_BULLETS.md`](docs/RESUME_BULLETS.md)
- [`docs/MODEL_CARD.md`](docs/MODEL_CARD.md)
- [`docs/VERIFICATION_CHECKLIST.md`](docs/VERIFICATION_CHECKLIST.md)
