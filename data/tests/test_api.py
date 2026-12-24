from __future__ import annotations

import pytest

fastapi = pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from lapcast import api  # noqa: E402


def test_health_and_forecast_fallback(monkeypatch):
    monkeypatch.setattr(api, "_model", None)
    monkeypatch.setattr(api, "load_model", lambda: None)
    with TestClient(api.app) as client:
        home = client.get("/")
        assert home.status_code == 200
        assert "Race Pace Studio" in home.text
        assert "Generate pace forecast" in home.text
        health = client.get("/health")
        assert health.status_code == 200
        response = client.post("/forecast", json={
            "recent_laps": [91.0, 90.8], "stint_baseline": 90.0,
            "horizon": 3, "tyre_age": 5, "compound": "MEDIUM",
        })
        assert response.status_code == 200
        payload = response.json()
        assert len(payload["forecast"]) == 3
        assert payload["forecast"][0]["p10_seconds"] <= payload["forecast"][0]["p50_seconds"]
        assert payload["source"] == "persistence_fallback_uncalibrated"
        assert payload["model_name"] == "persistence_fallback"
        assert payload["training_data_is_synthetic"] is None
        assert payload["interval_calibrated"] is False
        strategy = client.post("/strategy", json={
            "forecast": {
                "recent_laps": [91.0], "stint_baseline": 90.0,
                "horizon": 3, "tyre_age": 5,
            },
            "pit_loss_seconds": 20.0,
            "fresh_tyre_delta_seconds": -0.5,
        })
        assert strategy.status_code == 200
        assert strategy.json()["scenario_only"] is True
