"""Fit LapCast estimators, optionally using race-disjoint interval calibration."""

from __future__ import annotations

import argparse
import json
import pickle
from pathlib import Path

from lapcast.calibration import CalibratedForecastModel, RaceConformalCalibrator
from lapcast.config import Settings
from lapcast.dataset import make_examples
from lapcast.evaluation import temporal_split
from lapcast.experiment_log import log_experiment
from lapcast.models import (
    HistGradientBoostingModel,
    MovingAverageModel,
    PersistenceModel,
    RidgeModel,
    StintLinearModel,
)
from lapcast.openf1 import OpenF1Client
from lapcast.synthetic import generate_synthetic_race


def load_races(args):
    if args.synthetic:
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
                for index in range(1, args.races + 1)
            )
        ]
    client = OpenF1Client(Settings.from_env())
    sessions, payloads = client.fetch_season(args.year)
    print(client.skipped_report())
    if client.schema_warnings:
        print("OpenF1 schema warnings:")
        print("\n".join(client.schema_warnings))
    return [
        {"session": session, **payloads[str(session["session_key"])], "is_synthetic": False}
        for session in sessions
        if str(session.get("session_key")) in payloads
        and str(session.get("session_type", "Race")).casefold() == "race"
    ]


def create_model(name: str, horizon: int):
    constructors = {
        "persistence": PersistenceModel,
        "moving_average": MovingAverageModel,
        "stint_linear": StintLinearModel,
        "ridge": RidgeModel,
        "hist_gradient_boosting": HistGradientBoostingModel,
    }
    if name in constructors:
        return constructors[name](horizon=horizon)
    if name in {"gru", "lstm", "tcn", "transformer"}:
        from lapcast.models.deep import DeepQuantileModel

        return DeepQuantileModel(architecture=name, horizon=horizon)
    raise ValueError(f"Unknown model: {name}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic", action="store_true", help="Use synthetic data only")
    parser.add_argument("--races", type=int, default=8)
    parser.add_argument("--year", type=int, default=2024)
    parser.add_argument("--horizon", type=int, choices=(1, 3, 5), default=5)
    parser.add_argument("--model", default="hist_gradient_boosting")
    parser.add_argument("--output", type=Path, default=Path("artifacts"))
    parser.add_argument(
        "--calibrate-intervals",
        action="store_true",
        help="Reserve later races for race-disjoint conformal interval calibration",
    )
    args = parser.parse_args()

    races = load_races(args)
    x, y, meta = make_examples(races, horizon=args.horizon)
    if x.empty:
        raise SystemExit("No valid training examples were produced.")

    fit_idx = list(range(len(x)))
    calibration_idx: list[int] = []
    if args.calibrate_intervals:
        split = temporal_split(meta, train_fraction=0.8)
        if split is None:
            raise SystemExit("Calibration requires at least two race groups.")
        fit_idx, calibration_idx, fit_races, calibration_races = split
        if len(calibration_races) < 4 or len(fit_races) < 3:
            raise SystemExit(
                "Race-conformal calibration needs at least four calibration races "
                "and three earlier training races; collect more race groups."
            )
        safe_fit = ~meta.iloc[fit_idx]["target_contains_control"].to_numpy(dtype=bool)
        fit_idx = [index for index, keep in zip(fit_idx, safe_fit, strict=True) if keep]
        if not fit_idx:
            raise SystemExit("No non-control training rows remain after filtering.")

    base_model = create_model(args.model, args.horizon).fit(x.iloc[fit_idx], y[fit_idx])
    training_is_synthetic = bool(meta["is_synthetic"].all())
    base_model.training_data_is_synthetic = training_is_synthetic
    calibrator = None
    deployed_model = base_model
    if args.calibrate_intervals:
        calibration_prediction = base_model.predict(x.iloc[calibration_idx])
        calibrator = RaceConformalCalibrator(target_coverage=0.8).fit(
            y[calibration_idx],
            calibration_prediction,
            meta.iloc[calibration_idx]["race_id"].to_numpy(),
        )
        deployed_model = CalibratedForecastModel(base_model, calibrator)

    args.output.mkdir(parents=True, exist_ok=True)
    is_deep = args.model in {"gru", "lstm", "tcn", "transformer"}
    suffix = ".pt" if is_deep else ".pkl"
    artifact_path = args.output / f"{args.model}{suffix}"
    if is_deep:
        import torch

        torch.save(deployed_model, artifact_path)
    else:
        # Pickle is convenient locally; load only artifacts you created and trust.
        with artifact_path.open("wb") as handle:
            pickle.dump(deployed_model, handle)

    fitted_meta = meta.iloc[fit_idx].copy()
    fitted_meta.to_csv(args.output / "training_rows.csv", index=False, encoding="utf-8")
    summary = {
        "model": args.model,
        "rows_used_to_fit": len(fit_idx),
        "calibration_rows": len(calibration_idx),
        "calibration_races": calibrator.calibration_races if calibrator else 0,
        "calibration_margins_seconds": calibrator.margins_seconds.tolist() if calibrator else None,
        "horizon": args.horizon,
        "training_data_is_synthetic": training_is_synthetic,
        "fit_seconds": base_model.fit_seconds,
        "artifact_path": artifact_path.as_posix(),
    }
    with (args.output / "training_summary.json").open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
    log_experiment(summary)
    print(
        f"Saved model artifact to {artifact_path.resolve()}; "
        f"fit_rows={len(fit_idx)}; calibration_rows={len(calibration_idx)}"
    )


if __name__ == "__main__":
    main()
