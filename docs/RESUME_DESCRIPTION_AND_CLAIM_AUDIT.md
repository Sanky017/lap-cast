# LapCast — Resume Description + Claim Audit

Purpose: give you resume-ready wording where **every sentence is defensible in an interview**, plus an audit showing exactly what backs each claim and what you must not say.

Read the audit before you paste anything. Two statuses matter most:

- **VERIFIED-IN-REPO** — the feature exists in source and I can point to it. Safe to claim.
- **USER-REPORTED** — a number that came from *your* Windows runs, not from my environment. Safe to claim only because *you* ran it; be ready to show the log or file.
- **UNVERIFIED** — code exists but has never been executed successfully. Do not claim it works.
- **DO-NOT-CLAIM** — explicitly unsupported or misleading.

---

## 1. One-line project summary

> **LapCast** — A local-first Formula 1 lap-pace forecasting MVP: an OpenF1 data pipeline, leakage-aware race-grouped evaluation, quantile forecasts, and a FastAPI dashboard for assumption-based pit-window comparison.

## 2. Resume bullets (recommended — safest defensible version)

Four bullets, no unverified numbers. Use these.

- Built **LapCast**, a local-first F1 lap-pace forecasting MVP in Python (FastAPI, scikit-learn, optional PyTorch) that ingests OpenF1 session data, forecasts p10/p50/p90 lap-time deltas at 1/3/5-lap horizons, and serves results through an interactive dashboard with downloadable JSON reports.
- Designed a **leakage-aware evaluation harness** — leave-one-race-out grouped CV, chronological temporal holdout, and paired race-level bootstrap confidence intervals — instead of row-level random splits, and used it to show that a simple persistence baseline outperformed histogram gradient boosting and a GRU on real 2024 data.
- Implemented a **data-cleaning and schema-resilience layer** for the OpenF1 API (safety-car/VSC/red-flag interval filtering, per-stint 107% outlier rejection, cached retries with backoff, and explicit warnings on missing expected fields) so imperfect upstream payloads fail loudly rather than silently corrupting features.
- Shipped a **transparent scenario calculator** for pit-window comparison that combines model quantiles with user-supplied pit-loss and tyre-degradation assumptions, documenting the modelling limits instead of presenting output as strategy advice.

## 3. Optional replacement bullets (only if you add measured numbers)

Use these **only** with the exact verified values in section 5, and keep the qualifiers:

- Evaluated forecasts across **[24]** race groups; persistence achieved **[1.347] s** grouped-CV and **[1.727] s** temporal-holdout MAE at horizon 1.
- Quantified a negative result: the GRU's paired MAE difference vs. persistence was **[+4.441] s**, 95% bootstrap CI **[[+2.653, +6.430]] s** — reporting it as evidence for the simpler model rather than tuning to hide it.
- Kept model inference at **[2.042] ms p50 / [2.395] ms p95** ([443]-byte serialized persistence artifact, CPU-only laptop).

## 4. Portfolio / GitHub project description

> LapCast is a CPU-only F1 lap-time forecasting MVP. It pulls session data from the OpenF1 API, cleans control-affected and pit laps, builds causal stint/weather/tyre-age features, and produces p10/p50/p90 forecasts for the next 1–5 laps. Models span past-only baselines, ridge, histogram gradient boosting, and optional quantile neural networks, evaluated with leave-one-race-out CV plus a chronological holdout and race-level bootstrap intervals. A FastAPI dashboard supports session import, manual entry, forecast charts, pit-window scenario comparison, and JSON report export.
>
> **Scope and honesty notes:** independent educational project, not affiliated with Formula 1; historical sessions are replay inputs, not live predictions; pit-window output is assumption-based scenario comparison, not a recommendation; OpenF1 public history starts in 2023, so pre-2023 seasons are not available through the current importer.

---

## 5. Claim audit

### A. Product and scope claims

| # | Claim | Evidence | Status | Guidance |
|---|---|---|---|---|
| A1 | Local-first MVP, not a hosted product | Runs via `uvicorn` on 127.0.0.1; `/docs` + `/openapi.json` 200 on your machine | **USER-REPORTED** | Say "local-first" / "runs locally". Never "deployed" or "in production". |
| A2 | Ingests OpenF1 session data | `src/lapcast/openf1.py`; routes `GET /api/sessions`, `GET /api/sessions/{key}/drivers` (`api.py:151,194`) | **VERIFIED-IN-REPO** | Claim the capability. The *end-to-end import flow* is **UNVERIFIED** — see A3. |
| A3 | The import flow works end-to-end in the browser | Implemented in `dashboard.py` + `api.py` v2 files; never executed | **UNVERIFIED** | Highest-risk claim. Test before an interviewer asks to see it. Until then phrase as "built" not "validated". |
| A4 | Manual-entry fallback | Dashboard manual inputs + "Reset example" | **VERIFIED-IN-REPO** | Safe. Browser behaviour still untested. |
| A5 | Forecast at 1/3/5-lap horizons, p10/p50/p90 | `dataset.py` horizons; pinball-loss quantile models in `models/deep.py` | **VERIFIED-IN-REPO** | Safe. |
| A6 | Pit-window scenario comparison | `POST /strategy` (`api.py:359`), `simulate_pit_window` (`strategy.py:10`) | **VERIFIED-IN-REPO** | Safe **only** with "assumption-based / scenario" wording. |
| A7 | Report download | Dashboard JSON export | **VERIFIED-IN-REPO** | Safe as "JSON report export". Not PDF. |
| A8 | OpenAPI reference at `/docs` | FastAPI default | **USER-REPORTED** (HTTP 200) | Safe. |
| A9 | Public data coverage from 2018 | UI/API gate `ge=2018` (`api.py:153`, `dashboard.py:41,149`) but OpenF1 history starts **2023** | **DO-NOT-CLAIM** | Known inconsistency. Say "2023 onward" until FastF1 is added or the gate is corrected. |
| A10 | Covers 2021 data | OpenF1 has no pre-2023 laps | **DO-NOT-CLAIM** | This is the gap you flagged. Don't imply multi-season coverage. |
| A11 | Multi-season model | Trained artifact is 2024-only (`fit_rows=13793`, `calibration_rows=3953`) | **DO-NOT-CLAIM** | Say "2024 season". |

### B. Data engineering claims

| # | Claim | Evidence | Status | Guidance |
|---|---|---|---|---|
| B1 | SC/VSC/red-flag lap filtering | `control_affected_laps` (`cleaning.py:22`) | **VERIFIED-IN-REPO** | Safe. Add that events lacking a lap number are skipped by design. |
| B2 | 107% per-stint outlier rejection | `clean_session` (`cleaning.py:117`) | **VERIFIED-IN-REPO** | Safe — note the threshold is per driver/stint, computed after control filtering. |
| B3 | On-disk cache with retry/backoff + `Retry-After` | `openf1.py` | **VERIFIED-IN-REPO** | Safe. Cache-bypass refresh path is the newer, untested part. |
| B4 | Schema-resilience warnings | `data_warnings` surfaced by API; `docs/API_ASSUMPTIONS.md` | **VERIFIED-IN-REPO** | Safe. Don't claim it guarantees field correctness. |
| B5 | Causal features (no future leakage) | stint/weather/tyre-age features, lag features, stint-start-baseline targets | **VERIFIED-IN-REPO** | Safe, and a strong interview talking point. |

### C. Modelling and evaluation claims

| # | Claim | Evidence | Status | Guidance |
|---|---|---|---|---|
| C1 | Baselines: persistence, moving average, stint linear | `models/baselines.py:53,79,109` | **VERIFIED-IN-REPO** | Safe. |
| C2 | Ridge + histogram gradient boosting | `models/classical.py:59,66` | **VERIFIED-IN-REPO** | Safe. |
| C3 | GRU / LSTM / TCN / Transformer quantile models | `models/deep.py` (`_ForecastNet`, `DeepQuantileModel`) | **VERIFIED-IN-REPO** | Implemented. But only GRU has been trained; LSTM/TCN/Transformer have **no real-data results**. Never list them as evaluated. |
| C4 | Race-grouped CV, not random splits | `leave_one_race_out` (`evaluation.py:41`) | **VERIFIED-IN-REPO** | Safe — and say "no row-level random splitting" explicitly. |
| C5 | Chronological temporal holdout | `temporal_split` (`evaluation.py:50`) | **VERIFIED-IN-REPO** | Safe. |
| C6 | Paired race-level bootstrap CIs | `paired_race_bootstrap` (`evaluation.py:63`) | **VERIFIED-IN-REPO** | Safe. |
| C7 | Race-disjoint conformal interval calibration | `RaceConformalCalibrator` (`calibration.py:60`), `minimum_races=4` | **VERIFIED-IN-REPO** (code) / **UNVERIFIED** (results) | Claim the *implementation*. Do **not** claim calibrated coverage — no calibrated report has been produced. |
| C8 | 24 race groups evaluated | `eval/report_real_core.json` | **USER-REPORTED** | Safe if you can open the report. |
| C9 | Persistence MAE 1.347 / 1.727 s (H=1) | README table from your run | **USER-REPORTED**, pre-calibration | Safe with the values. Always say *which* split. |
| C10 | GRU worse than persistence by +4.441 s, CI [+2.653, +6.430] | README + bootstrap output | **USER-REPORTED** | Strong honesty signal — keep it. |
| C11 | Any interval "coverage" as calibrated | Coverage 76.6–77.7% etc., **pre-conformal** | **DO-NOT-CLAIM** | Never say "calibrated uncertainty" or "80% coverage achieved". |
| C12 | "Probabilistic forecasting" | Quantile outputs exist and are reported | **VERIFIED-IN-REPO** as *method* | Acceptable: "quantile (p10/p50/p90) forecasts". Not "calibrated probabilistic". |
| C13 | Synthetic gate numbers (0.03937 / 0.02262 / 0.57460) | `scripts/ci_gate.py` output | **USER-REPORTED**, synthetic only | Never present as F1 performance. Usually better to omit from a resume entirely. |

### D. Performance and serving claims

| # | Claim | Evidence | Status | Guidance |
|---|---|---|---|---|
| D1 | 2.042 ms p50 / 2.395 ms p95 inference | `scripts/benchmark.py`, 300 calls | **USER-REPORTED**, estimator-only | Must say "model inference". This is **not** API latency. |
| D2 | 443-byte serialized artifact | persistence artifact | **USER-REPORTED** | Safe; pair with "CPU-only". |
| D3 | Hardware: Celeron N4000, Win10, Py3.11.9 | README benchmark table | **USER-REPORTED** | Safe, and it makes the latency more credible. |
| D4 | FastAPI forecast endpoint | `POST /forecast` (`api.py:322`) | **VERIFIED-IN-REPO** / `/docs` 200 **USER-REPORTED** | Fine. |
| D5 | "Deployed a FastAPI endpoint" (old `RESUME_BULLETS.md` wording) | Nothing deployed publicly | **DO-NOT-CLAIM** | ⚠️ **Fix this.** "Deployed" implies hosting. Say "built" / "served locally". |
| D6 | ONNX parity "tested to X max abs error" (old bullets) | `test_onnx.py`, `verify_onnx.py` exist | **UNVERIFIED** | Do not state a max-abs-error figure. The test has never been run against your saved GRU artifact. |
| D7 | Tests pass | Earlier `15 passed, 1 skipped` on Python 3.14; `13 passed` per README | **USER-REPORTED, STALE** | Don't quote a count. Repo now has **18 test functions** after the new API/data tests, none run. Say "offline test suite" or rerun first. |
| D8 | Lint clean | `ruff` reported passing earlier | **USER-REPORTED, STALE** | Same: don't quote until rerun on the current files. |

### E. Overall framing claims

| # | Claim | Status | Guidance |
|---|---|---|---|
| E1 | "MVP" | **Supported** | Correct framing for what this is. |
| E2 | "Production-ready product" | **DO-NOT-CLAIM** | Importer unvalidated, single-season model, no hosting, no auth, no monitoring. |
| E3 | "Live telemetry" | **DO-NOT-CLAIM** | OpenF1 historical only. |
| E4 | "Proven race-strategy advantage" / "optimizer" | **DO-NOT-CLAIM** | No strategy backtest; `STRATEGY_SIMULATOR.md` says so explicitly. |
| E5 | "Deep learning model" (as *your* deliverable) | **DO-NOT-CLAIM** | You trained persistence as the serving model. Never imply a DL win. |
| E6 | Affiliated with F1 / official | **DO-NOT-CLAIM** | Independent educational project — keep the disclaimer. |

---

## 6. Before you send this to a recruiter

The three claims most likely to break under questioning, in order:

1. **A3 — the importer.** It's the flashiest feature and the least validated. Run it once end-to-end (import a 2024 race → driver → forecast → report) and screenshot it. If it fails, either fix it or drop A2/A3 from the resume and lead with the evaluation work, which is genuinely strong.
2. **D5 — "deployed."** Gingerbread word that invites "where can I try it?" Delete it.
3. **C11 / D6 — calibrated intervals and ONNX parity.** Both are implemented, neither has produced a verified number. Describe them as design choices, not results.

Then fix the standing inconsistency in **A9/A10** — either correct the year gate to 2023 or add the FastF1 source — because an interviewer who tries a 2021 season will hit the same gap you did.

## 7. Interview-ready one-liner

> "I built LapCast, a local-first F1 lap-time forecasting MVP. The most useful result was negative: on real 2024 data a persistence baseline beat both gradient boosting and a GRU, with a bootstrap confidence interval showing the gap wasn't noise — so I shipped the simple model and documented why, rather than tuning until the neural net looked good."
