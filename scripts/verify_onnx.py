"""Verify a saved LapCast deep artifact against ONNX Runtime at batch sizes 1 and 4."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from scripts.export_onnx import export_model


def make_probe_rows(predictor, row_count: int) -> pd.DataFrame:
    encoder = predictor.encoder
    rows = []
    for row_index in range(row_count):
        row = {}
        for column in encoder.columns:
            if column in encoder.categories:
                categories = encoder.categories[column]
                row[column] = categories[row_index % len(categories)] if categories else "unknown"
            else:
                center = float(encoder.medians.get(column, 0.0))
                row[column] = center + 0.01 * row_index
        rows.append(row)
    return pd.DataFrame(rows, columns=encoder.columns)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("model", type=Path, help="Trusted trained GRU/LSTM/TCN/Transformer .pt artifact")
    parser.add_argument("--output", type=Path, default=Path("artifacts/lapcast_verified.onnx"))
    parser.add_argument("--atol", type=float, default=1e-4)
    parser.add_argument("--rtol", type=float, default=1e-4)
    args = parser.parse_args()
    if not args.model.exists():
        raise SystemExit(f"Model not found: {args.model}")

    import onnx
    import onnxruntime as ort

    saved_model = torch.load(args.model, map_location="cpu", weights_only=False)
    predictor = getattr(saved_model, "model", saved_model)
    if not hasattr(predictor, "network"):
        raise SystemExit("Artifact does not contain a PyTorch deep network")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    export_model(saved_model, args.output)
    onnx.checker.check_model(onnx.load(args.output))
    session = ort.InferenceSession(str(args.output), providers=["CPUExecutionProvider"])

    for batch_size in (1, 4):
        frame = make_probe_rows(predictor, batch_size)
        raw = predictor.encoder.transform(frame)
        matrix = np.nan_to_num(
            (raw - predictor.means) / predictor.scales,
            nan=0.0,
            posinf=0.0,
            neginf=0.0,
        )
        sequence, context = predictor._split(matrix)
        with torch.inference_mode():
            torch_output = saved_model.predict(frame)
        onnx_output = session.run(
            ["quantiles"],
            {"sequence": sequence, "context": context},
        )[0]
        calibrator = getattr(saved_model, "calibrator", None)
        if calibrator is not None:
            onnx_output = calibrator.transform(onnx_output)
        np.testing.assert_allclose(
            torch_output,
            onnx_output,
            atol=args.atol,
            rtol=args.rtol,
        )
        print(f"Batch {batch_size}: PyTorch/ONNX parity within configured tolerance")

    print(f"Verified saved artifact and exported ONNX model: {args.output}")


if __name__ == "__main__":
    main()
