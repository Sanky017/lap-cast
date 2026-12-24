"""Measure repeated local inference latency (p50/p95) and model artifact size."""

from __future__ import annotations

import argparse
import json
import pickle
import statistics
import time
from pathlib import Path

import numpy as np
import pandas as pd


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=Path("artifacts/hist_gradient_boosting.pkl"))
    parser.add_argument("--iterations", type=int, default=300)
    parser.add_argument("--output", type=Path, default=Path("artifacts/latency.json"))
    args = parser.parse_args()
    if not args.model.exists():
        raise SystemExit(f"Model not found: {args.model}. Train one first with scripts/train.py")
    if args.model.suffix.lower() != ".pkl":
        raise SystemExit("This benchmark script currently supports trusted .pkl estimator artifacts")
    with args.model.open("rb") as handle:
        model = pickle.load(handle)  # Never load a pickle from an untrusted source.
    row = pd.DataFrame([{
        "tyre_age": 12.0, "stint_number": 2.0, "lap_number": 22.0,
        "stint_baseline": 90.0, "laps_remaining_proxy": 10.0,
        "track_temperature": 34.0, "air_temperature": 25.0, "rainfall": 0.0,
        "compound_soft": 0.0, "compound_medium": 1.0, "compound_hard": 0.0,
        "compound_intermediate": 0.0, "compound_wet": 0.0,
        "lap_time_lag_1": 91.0, "lap_time_lag_2": 90.9,
        "lap_time_lag_3": 90.8, "lap_time_lag_4": 90.7, "lap_time_lag_5": 90.6,
        "circuit_id": "benchmark",
    }])
    samples = []
    for _ in range(max(1, args.iterations)):
        start = time.perf_counter()
        model.predict(row)
        samples.append((time.perf_counter() - start) * 1000.0)
    samples.sort()
    result = {
        "model": str(args.model),
        "iterations": len(samples),
        "latency_ms_p50": float(statistics.median(samples)),
        "latency_ms_p95": float(np.quantile(samples, 0.95)),
        "artifact_size_bytes": args.model.stat().st_size,
        "hardware": "local CPU; record processor details manually",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
