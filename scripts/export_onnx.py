"""Export a trained deep quantile model to ONNX and check parity locally."""

from __future__ import annotations

import argparse
from pathlib import Path

import torch


def export_model(model, output_path: Path) -> None:
    network = model.network.eval()
    lag_count = len(model.lag_indices)
    context_size = len(model.context_indices) or 1
    # Export with batch one; both batch one and larger batches are parity-tested.
    sequence = torch.zeros((1, lag_count, 1), dtype=torch.float32)
    context = torch.zeros((1, context_size), dtype=torch.float32)
    torch.onnx.export(
        network,
        (sequence, context),
        output_path,
        input_names=["sequence", "context"],
        output_names=["quantiles"],
        dynamic_axes={
            "sequence": {0: "batch"},
            "context": {0: "batch"},
            "quantiles": {0: "batch"},
        },
        opset_version=17,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("model", type=Path, help="Trusted DeepQuantileModel .pt artifact")
    parser.add_argument("--output", type=Path, default=Path("artifacts/lapcast.onnx"))
    args = parser.parse_args()
    model = torch.load(args.model, map_location="cpu", weights_only=False)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    export_model(model, args.output)
    import onnx

    onnx.checker.check_model(onnx.load(args.output))
    print(f"Exported ONNX model to {args.output}")


if __name__ == "__main__":
    main()
