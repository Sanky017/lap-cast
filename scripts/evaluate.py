"""Race-grouped CV and temporal holdout evaluation; writes report incrementally."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from lapcast.calibration import RaceConformalCalibrator
from lapcast.dataset import make_examples
from lapcast.evaluation import (
    grouped_race_splits,
    paired_race_bootstrap,
    regression_metrics,
    temporal_split,
)
from lapcast.models import (
    HistGradientBoostingModel,
    MovingAverageModel,
    PersistenceModel,
    RidgeModel,
    StintLinearModel,
)
from lapcast.synthetic import generate_synthetic_race

MODEL_NAMES = [
    "persistence", "moving_average", "stint_linear", "ridge",
    "hist_gradient_boosting", "gru", "lstm", "tcn", "transformer",
]
BASELINE_NAMES = {
    "persistence", "moving_average", "stint_linear", "ridge",
    "hist_gradient_boosting",
}


def make_model(name: str, horizon: int):
    constructors = {
        "persistence": PersistenceModel,
        "moving_average": MovingAverageModel,
        "stint_linear": StintLinearModel,
        "ridge": RidgeModel,
        "hist_gradient_boosting": HistGradientBoostingModel,
    }
    if name in constructors:
        return constructors[name](horizon=horizon)
    from lapcast.models.deep import DeepQuantileModel

    return DeepQuantileModel(
        architecture=name, horizon=horizon, epochs=10, hidden=20, seed=42
    )


def load_synthetic_races(count: int):
    return [
        {
            "session": race.session,
            "laps": race.laps,
            "stints": race.stints,
            "weather": race.weather,
            "race_control": race.race_control,
            "is_synthetic": True,
        }
        for race in (
            generate_synthetic_race(race_id=index)
            for index in range(1, count + 1)
        )
    ]


def _folds(meta: pd.DataFrame):
    folds = [
        (train, test, f"leave_one_race_out:{race}", "grouped_cv")
        for train, test, race in grouped_race_splits(meta)
    ]
    temporal = temporal_split(meta)
    if temporal:
        train, test, train_ids, test_ids = temporal
        folds.append(
            (
                train,
                test,
                f"temporal:{','.join(train_ids)}=>{','.join(test_ids)}",
                "temporal_holdout",
            )
        )
    return folds


def _aggregate(y, pred, meta, indices, horizon):
    subset_meta = meta.iloc[indices].reset_index(drop=True)
    per_horizon = []
    for h in range(horizon):
        metric = regression_metrics(y[indices, h], pred[:, h, :])
        metric["horizon"] = h + 1
        per_horizon.append(metric)

    by_compound = {}
    compounds = subset_meta["compound"].astype(str).to_numpy()
    for compound in sorted(set(compounds)):
        mask = compounds == compound
        by_compound[compound] = [
            regression_metrics(y[indices[mask], h], pred[mask, h, :])
            for h in range(horizon)
        ]

    control_slices = {}
    for h in range(horizon):
        event_column = f"target_safety_control_h{h + 1}"
        labels = (
            subset_meta[event_column].to_numpy(dtype=bool)
            if event_column in subset_meta
            else np.zeros(len(indices), dtype=bool)
        )
        control_slices[f"h{h + 1}"] = {
            "with_control_target": regression_metrics(
                y[indices[labels], h], pred[labels, h, :]
            ),
            "without_control_target": regression_metrics(
                y[indices[~labels], h], pred[~labels, h, :]
            ),
        }
    return {
        "per_horizon": per_horizon,
        "by_compound": by_compound,
        "control_slices": control_slices,
    }


def _feature_ablation(x: pd.DataFrame, mode: str) -> pd.DataFrame:
    if mode == "no_weather":
        return x.drop(
            columns=["track_temperature", "air_temperature", "rainfall"],
            errors="ignore",
        )
    if mode == "no_lags":
        return x.drop(
            columns=[column for column in x if column.startswith("lap_time_lag_")],
            errors="ignore",
        )
    if mode == "no_tyre_age":
        return x.drop(columns=["tyre_age"], errors="ignore")
    return x


def _write_report(path: Path, report: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
    temporary.replace(path)


def _evaluate_model(name, horizon, x, y, meta, folds, ablation=None):
    x_used = _feature_ablation(x, ablation) if ablation else x
    grouped_prediction = np.full((len(x), horizon, 3), np.nan, dtype=float)
    temporal_prediction = np.full((len(x), horizon, 3), np.nan, dtype=float)
    fold_records = []
    calibration_margins = []
    calibrated_folds = 0
    total_fit = 0.0
    total_predict = 0.0
    size_bytes = 0
    predict_seconds_per_row = []

    for train_idx, test_idx, fold_name, split_kind in folds:
        if len(train_idx) == 0 or len(test_idx) == 0:
            continue
        # Reserve later training races for calibration. Neither this race split nor
        # the outer test races are used to fit the predictive model.
        inner = temporal_split(meta.iloc[train_idx], train_fraction=0.8)
        if inner is not None:
            core_relative, calibration_relative, core_races, calibration_races = inner
            core_idx = train_idx[core_relative]
            calibration_idx = train_idx[calibration_relative]
        else:
            core_idx = train_idx
            calibration_idx = np.array([], dtype=int)
            core_races, calibration_races = [], []
        safe_core = ~meta.iloc[core_idx]["target_contains_control"].to_numpy(dtype=bool)
        core_idx = core_idx[safe_core]
        can_calibrate = (
            len(calibration_races) >= 4
            and len(core_races) >= 3
            and len(core_idx) > 0
        )
        if not can_calibrate:
            # Small synthetic CV folds use raw intervals; real folds with enough
            # groups use the race-disjoint conformal calibration path.
            safe_train = ~meta.iloc[train_idx]["target_contains_control"].to_numpy(dtype=bool)
            core_idx = train_idx[safe_train]
            calibration_idx = np.array([], dtype=int)
        if len(core_idx) == 0:
            continue

        model = make_model(name, horizon)
        model.fit(x_used.iloc[core_idx], y[core_idx])
        total_fit += model.fit_seconds
        size_bytes = max(size_bytes, model.size_bytes)
        calibrator = None
        calibration_seconds = 0.0
        if can_calibrate:
            started = time.perf_counter()
            calibration_prediction = model.predict(x_used.iloc[calibration_idx])
            calibrator = RaceConformalCalibrator(target_coverage=0.8).fit(
                y[calibration_idx],
                calibration_prediction,
                meta.iloc[calibration_idx]["race_id"].to_numpy(),
            )
            calibration_seconds = time.perf_counter() - started
            calibration_margins.append(calibrator.margins_seconds)
            calibrated_folds += 1

        started = time.perf_counter()
        predicted = model.predict(x_used.iloc[test_idx])
        if calibrator is not None:
            predicted = calibrator.transform(predicted)
        elapsed = time.perf_counter() - started
        total_predict += elapsed + calibration_seconds
        predict_seconds_per_row.append(elapsed / max(1, len(test_idx)))
        destination = grouped_prediction if split_kind == "grouped_cv" else temporal_prediction
        destination[test_idx] = predicted
        fold_records.append(
            {
                "split": fold_name,
                "type": split_kind,
                "model_train_rows": int(len(core_idx)),
                "calibration_rows": int(len(calibration_idx)) if calibrator else 0,
                "calibration_races": int(len(calibration_races)) if calibrator else 0,
                "interval_calibrated": calibrator is not None,
                "test_rows": int(len(test_idx)),
                "calibration_margin_seconds": (
                    calibrator.margins_seconds.tolist() if calibrator else None
                ),
            }
        )

    result = {"folds": fold_records}
    grouped_valid = np.flatnonzero(np.isfinite(grouped_prediction).all(axis=(1, 2)))
    temporal_valid = np.flatnonzero(np.isfinite(temporal_prediction).all(axis=(1, 2)))
    result["grouped_cv"] = (
        _aggregate(y, grouped_prediction[grouped_valid], meta, grouped_valid, horizon)
        if len(grouped_valid)
        else None
    )
    result["temporal_holdout"] = (
        _aggregate(y, temporal_prediction[temporal_valid], meta, temporal_valid, horizon)
        if len(temporal_valid)
        else None
    )
    result["interval_calibration"] = {
        "method": "race-disjoint conformal widening of p10/p90; p50 unchanged",
        "target_coverage": 0.8,
        "calibrated_folds": calibrated_folds,
        "fold_count": len(fold_records),
        "mean_margin_seconds_by_step": (
            np.mean(np.stack(calibration_margins), axis=0).tolist()
            if calibration_margins else None
        ),
        "note": "Small folds with fewer than four calibration races use raw intervals.",
    }
    result["runtime_seconds"] = {
        "fit_total": total_fit,
        "predict_total_including_calibration": total_predict,
        "predict_seconds_per_row_median": float(np.median(predict_seconds_per_row)) if predict_seconds_per_row else None,
        "predict_seconds_per_row_p95": float(np.quantile(predict_seconds_per_row, 0.95)) if predict_seconds_per_row else None,
    }
    result["model_size_bytes"] = int(size_bytes)
    result["_grouped_prediction"] = grouped_prediction
    result["_temporal_prediction"] = temporal_prediction
    return result


def _paired_ci_for_horizon(model_prediction, baseline_prediction, truth, meta, repetitions=2000):
    valid = np.isfinite(model_prediction) & np.isfinite(baseline_prediction) & np.isfinite(truth)
    if not valid.any():
        return {"n_races": 0, "mae_difference": None, "ci95_low": None, "ci95_high": None}
    return paired_race_bootstrap(
        truth[valid], model_prediction[valid], baseline_prediction[valid],
        meta.loc[valid, "race_id"].to_numpy(), repetitions=repetitions,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic", action="store_true", help="Use offline synthetic races")
    parser.add_argument("--races", type=int, default=6)
    parser.add_argument("--year", type=int, default=2024)
    parser.add_argument("--horizons", type=int, nargs="+", default=[1, 3, 5], choices=[1, 3, 5])
    parser.add_argument("--output", type=Path, default=Path("eval/report.json"))
    parser.add_argument("--models", nargs="+", default=MODEL_NAMES)
    parser.add_argument("--bootstrap-repetitions", type=int, default=2000)
    args = parser.parse_args()

    if not args.synthetic:
        from lapcast.config import Settings
        from lapcast.openf1 import OpenF1Client

        client = OpenF1Client(Settings.from_env())
        sessions, payloads = client.fetch_season(args.year)
        print(client.skipped_report())
        races = [
            {"session": session, **payloads[str(session["session_key"])], "is_synthetic": False}
            for session in sessions
            if str(session.get("session_key")) in payloads
            and str(session.get("session_type", "Race")).lower() == "race"
        ]
    else:
        races = load_synthetic_races(args.races)

    report = {
        "status": "running",
        "data_source": "synthetic" if args.synthetic else "openf1",
        "synthetic_rows_must_not_be_reported_as_real": bool(args.synthetic),
        "models": {},
        "paired_bootstrap": {},
        "assumptions": [
            "Non-deep intervals use in-training residual quantiles and are not calibrated guarantees.",
            "Control slices require race-control events with usable lap numbers.",
            "The grouped CV estimate and temporal holdout are reported separately.",
        ],
    }
    prediction_cache = {}

    for horizon in args.horizons:
        x, y, meta = make_examples(races, horizon=horizon, include_control=True)
        if x.empty:
            raise SystemExit("No usable examples; check session data and API schema.")
        folds = _folds(meta)
        if len(np.unique(meta["race_id"].astype(str))) < 2:
            raise SystemExit("At least two races are required for grouped evaluation.")
        horizon_key = f"h{horizon}"
        prediction_cache[horizon_key] = {}

        for name in args.models:
            print(f"Evaluating {name}, horizon={horizon}; examples={len(x)}", flush=True)
            raw = _evaluate_model(name, horizon, x, y, meta, folds)
            prediction_cache[horizon_key][name] = raw["_grouped_prediction"]
            public = {key: value for key, value in raw.items() if not key.startswith("_")}
            report["models"].setdefault(name, {})[horizon_key] = public
            _write_report(args.output, report)
            print(f"Finished {name}, horizon={horizon}; report saved", flush=True)

        if "hist_gradient_boosting" in args.models:
            for ablation in ("no_weather", "no_lags", "no_tyre_age"):
                print(f"Ablation {ablation}, horizon={horizon}", flush=True)
                raw = _evaluate_model(
                    "hist_gradient_boosting", horizon, x, y, meta, folds, ablation
                )
                name = f"hist_gradient_boosting_{ablation}"
                report["models"].setdefault(name, {})[horizon_key] = {
                    key: value for key, value in raw.items() if not key.startswith("_")
                }
                _write_report(args.output, report)

        # Paired race bootstrap against the best classical baseline by grouped-CV MAE.
        baseline_candidates = [
            name for name in BASELINE_NAMES
            if name in prediction_cache[horizon_key]
        ]
        if baseline_candidates:
            for model_name, prediction in prediction_cache[horizon_key].items():
                step_results = {}
                for step in range(horizon):
                    step_scores = {}
                    for baseline_name in baseline_candidates:
                        baseline_metrics = report["models"][baseline_name][horizon_key].get("grouped_cv")
                        step_scores[baseline_name] = (
                            baseline_metrics["per_horizon"][step]["mae"]
                            if baseline_metrics and len(baseline_metrics["per_horizon"]) > step
                            else float("inf")
                        )
                    step_best = min(step_scores, key=step_scores.get)
                    step_baseline = prediction_cache[horizon_key][step_best][:, step, 1]
                    step_results[f"step_{step + 1}"] = {
                        "compared_with": step_best,
                        "mae_difference_ci95": _paired_ci_for_horizon(
                            prediction[:, step, 1], step_baseline, y[:, step], meta,
                            repetitions=args.bootstrap_repetitions,
                        ),
                    }
                report["paired_bootstrap"].setdefault(model_name, {})[horizon_key] = step_results
            _write_report(args.output, report)

    report["deep_vs_gradient_boosting"] = {}
    for name in ("gru", "lstm", "tcn", "transformer"):
        if name not in report["models"] or "hist_gradient_boosting" not in report["models"]:
            continue
        report["deep_vs_gradient_boosting"][name] = {}
        for horizon_key, deep_result in report["models"][name].items():
            gbm_result = report["models"]["hist_gradient_boosting"].get(horizon_key, {})
            comparison = {}
            for split_name in ("grouped_cv", "temporal_holdout"):
                deep_metrics = deep_result.get(split_name)
                gbm_metrics = gbm_result.get(split_name)
                if not deep_metrics or not gbm_metrics:
                    comparison[split_name] = {"available": False}
                    continue
                deep_mae = [row["mae"] for row in deep_metrics["per_horizon"]]
                gbm_mae = [row["mae"] for row in gbm_metrics["per_horizon"]]
                comparison[split_name] = {
                    "available": True,
                    "deep_mae_by_step_seconds": deep_mae,
                    "gradient_boosting_mae_by_step_seconds": gbm_mae,
                    "beats_gradient_boosting_by_step": [
                        d is not None and g is not None and d < g
                        for d, g in zip(deep_mae, gbm_mae, strict=True)
                    ],
                }
            report["deep_vs_gradient_boosting"][name][horizon_key] = comparison

    report["status"] = "completed"
    report["interpretation"] = (
        "The deep_vs_gradient_boosting section explicitly compares held-out MAE by forecast step. "
        "No model family is assumed to win; synthetic results are not real-world evidence."
    )
    _write_report(args.output, report)
    print(f"Evaluation complete: {args.output}")


if __name__ == "__main__":
    main()
