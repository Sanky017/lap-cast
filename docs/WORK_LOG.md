# Work log

A chronological record of how LapCast went from a local evaluation project to a deployed,
documented MVP. The point of this file is traceability: each stage below maps to a commit, and
each claim in the README should be answerable by something in this repository.

---

## At a glance

| | |
|---|---|
| Live service | <https://lapcast.embarko.app> — dashboard at `/`, API reference at `/docs` |
| Served model | Persistence, trained on 24 real OpenF1 2024 race sessions, race-disjoint calibrated |
| Health | `/health` → `model_loaded: true`; `/forecast` → `source: model`, `interval_calibrated: true` |
| Tests | Offline suite passes (`17 passed, 1 skipped`); CI green on Python 3.11 and 3.12 |
| Licence | MIT |
| Data floor | 2023 onward (OpenF1 coverage) |

---

## Stage 1 — Evaluation foundation (pre-existing)

The forecasting work already existed before this log: OpenF1 client with caching and retry,
leakage-aware cleaning, causal features, baselines plus ridge / histogram gradient boosting /
optional PyTorch quantile models, leave-one-race-out CV, chronological holdout, and paired
race-level bootstrap intervals.

Headline finding, unchanged since: **persistence beat both histogram gradient boosting and a
GRU** on real 2024 data. At horizon 1 the GRU's paired MAE difference versus persistence was
**+4.441 s, 95% CI [+2.653, +6.430] s**. That negative result is reported rather than tuned
away, and it is why the serving model is the simple one.

Evidence: `eval/report_real_core.json` (`status: completed`).

## Stage 2 — Deployment path

Added a deployable entrypoint (`deploy/main.py`) that reads `PORT`, binds `0.0.0.0`, and keeps
its cache under `DATA_DIR`, plus pinned `requirements.txt`. The FastAPI service exposes the
dashboard, `/forecast`, `/strategy`, `/health`, and `/docs`.

Commit: `71352ae` — *Deploy-ready app, trained artifact, honest 2023 season floor*

## Stage 3 — Model provenance

The originally served artifact was never present in this environment, so the service answered
with its transparent fallback (`source: persistence_fallback_uncalibrated`). A trained artifact
was then produced from live OpenF1 data:

- 24 race sessions fetched, 20 race groups with usable examples
- 16 fit races / 11,161 rows; 4 race-disjoint calibration races / 3,522 rows
- Calibration margins: `[0.055, 0.019, 0.0, 0.0, 0.0]` seconds per step
- Serialized artifact: 743 bytes

Provenance: `deploy/artifacts/training_summary.json`. The model card
(`docs/MODEL_CARD.md`) keeps this artifact explicitly separate from the evaluation report,
because they come from different runs and should not be conflated.

Commit: `a93f02f` — *Ship the trained artifact so deploy/ runs without retraining*

**Note on a real bug found here.** The first deploy with the artifact returned
`ModuleNotFoundError: No module named 'sklearn'` on unpickle. The estimator is numpy-only, but
importing `lapcast.models` pulls in the scikit-learn-backed models. Fixed by declaring
scikit-learn in `requirements.txt`. This is the class of defect the offline tests could not
catch, because they never unpickle inside the deployed container.

## Stage 4 — Honesty fixes

- Season floor corrected from **2018 to 2023** in the API query, the dashboard input, and the
  client-side validation. `year=2021` now returns `422` instead of silently implying coverage
  the source cannot provide.
- Dashboard gained a favicon and meta description; the import copy states the 2023 limit.

## Stage 5 — Repository consolidation

Two histories had diverged: the published repository and the deploy-ready tree. They were
merged with `--allow-unrelated-histories`, keeping the newer versions of `.gitignore`,
`README.md`, `api.py`, and `dashboard.py`.

Commit: `d20f22c` — *Merge GitHub history with deploy-ready app*

The merge deliberately preserved `eval/report_real_core.json` and
`eval/report_real_partial.json`. A force-push would have destroyed the only committed evidence
for the README's headline numbers.

## Stage 6 — Presentation and cleanup

Commit: `be0bb38` — *Add MIT license, dashboard screenshot, model card, CI badge, and cleanup*

- MIT `LICENSE`
- CI badge and a real screenshot in the README
- `docs/MODEL_CARD.md` replacing the unfilled template
- Removed: the template, a stale duplicate of `tests/test_api.py` under `data/`, the leftover
  `UPDATE_FILES.txt` manifest, and an `eval/report.json` that was byte-identical to
  `eval/report_real_partial.json` (verified with `cmp` before deletion, not assumed)

The screenshot was captured by driving the live app in a headless browser: load sessions (30
returned) → load drivers (19 returned) → apply → generate forecast. That doubles as the
end-to-end import check.

---

## Verification evidence

| Claim | How it was checked |
|---|---|
| Import works end to end | Browser-driven against live OpenF1; 30 sessions, 19 drivers, forecast rendered |
| Model is serving, not the fallback | `/health` → `model_loaded: true`; `/forecast` → `source: model` |
| Intervals are calibrated | `/forecast` → `interval_calibrated: true`; margins in `training_summary.json` |
| Season floor is honest | `year=2024` → 200, `year=2021` → 422 |
| Tests pass | `pytest` locally (17 passed, 1 skipped); CI green on 3.11/3.12 |
| Lint enforced | `ruff` runs in CI on every push |

## Corrections made during this work

Recorded because they are part of the engineering story:

1. The first thing deployed publicly was a **write-up about the project**, not the project. The
   service was deployed afterwards; the report page remains a separate, clearly distinct app.
2. The deployed artifact initially failed to load (missing `sklearn` in requirements), so the
   first live deploy served the fallback while appearing healthy. Caught by checking
   `/forecast`, not just `/health`.
3. The 2018 season floor was misleading for a 2023-onward data source. Corrected rather than
   documented around.

---

## Known gaps

- **No pre-2023 data.** OpenF1 begins in 2023; a FastF1 adapter would be needed for 2021 and
  earlier. Not implemented. Do not claim multi-season coverage.
- **No calibrated coverage report.** The conformal calibrator is implemented and the shipped
  artifact carries margins, but no report has measured post-calibration coverage against the
  80% target.
- **ONNX verification unmeasured.** `tests/test_onnx.py` is skipped locally without torch, and
  no parity figure exists for the saved GRU artifact.
- **Pit-window output is a scenario, not advice.** Pit loss and fresh-tyre behaviour are
  user-supplied constants. There is no strategy backtest.
- **Single-season model.** Trained on 2024 races only.

---

## Redeploying

```cmd
python -m pip install -e ".[dev,serve]"
python scripts/train.py --year 2024 --horizon 5 --model persistence --calibrate-intervals
python -m pytest -q
uvicorn lapcast.api:app --host 127.0.0.1 --port 8000
```

For the hosted service, the deployable folder is `deploy/` (entrypoint, requirements,
`embarko.json`, artifact). `deploy/artifacts/training_summary.json` records the provenance of
the served model.
