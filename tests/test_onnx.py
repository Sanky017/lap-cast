from __future__ import annotations

import numpy as np
import pandas as pd
import pytest


def test_onnxruntime_matches_torch(tmp_path):
    torch = pytest.importorskip("torch")
    pytest.importorskip("onnx")
    ort = pytest.importorskip("onnxruntime")
    from lapcast.models.deep import DeepQuantileModel
    from scripts.export_onnx import export_model

    rng = np.random.default_rng(11)
    n = 48
    x = pd.DataFrame({
        "tyre_age": rng.uniform(1, 20, n),
        "stint_baseline": np.full(n, 90.0),
        "lap_time_lag_1": rng.normal(91, 0.3, n),
        "lap_time_lag_2": rng.normal(90.9, 0.3, n),
        "lap_time_lag_3": rng.normal(90.8, 0.3, n),
        "circuit_id": ["X", "Y"] * (n // 2),
    })
    y = rng.normal(0.5, 0.2, (n, 2)).astype(np.float32)
    model = DeepQuantileModel(architecture="gru", horizon=2, epochs=2, hidden=8).fit(x, y)
    path = tmp_path / "test.onnx"
    export_model(model, path)

    raw = model.encoder.transform(x.iloc[:4])
    matrix = np.nan_to_num((raw - model.means) / model.scales, nan=0.0, posinf=0.0, neginf=0.0)
    sequence, context = model._split(matrix)
    with torch.inference_mode():
        torch_output = model.network(torch.from_numpy(sequence), torch.from_numpy(context)).numpy()
    session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    ort_output = session.run(["quantiles"], {"sequence": sequence, "context": context})[0]
    assert np.allclose(torch_output, ort_output, atol=1e-4, rtol=1e-4)
