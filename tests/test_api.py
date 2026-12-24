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


def test_openf1_session_import_endpoints(monkeypatch):
    session = {
        "session_key": 2024123,
        "meeting_key": 1240,
        "session_name": "Race",
        "session_type": "Race",
        "circuit_short_name": "Example GP",
        "country_name": "Exampleland",
        "date_start": "2024-06-01T12:00:00Z",
    }
    laps = [
        {
            "session_key": 2024123,
            "driver_number": 44,
            "lap_number": lap,
            "lap_duration": 90.0 + lap / 10,
            "is_pit_out_lap": False,
            "date_start": f"2024-06-01T12:{lap:02d}:00Z",
        }
        for lap in range(1, 6)
    ]
    stints = [{
        "session_key": 2024123,
        "driver_number": 44,
        "stint_number": 1,
        "compound": "SOFT",
        "tyre_age_at_start": 0,
        "lap_start": 1,
        "lap_end": 5,
    }]

    class FakeClient:
        schema_warnings = []
        skipped = []

        def __init__(self, settings):
            pass

        def fetch_sessions(self, year=None, refresh=False):
            return [session]

        def get(self, endpoint, params=None, refresh=False):
            if endpoint == "sessions":
                return [session]
            if endpoint == "drivers":
                return [{"driver_number": 44, "full_name": "Example Driver", "name_acronym": "EXA"}]
            return []

        def fetch_session(self, session_key, refresh=False, allow_partial=False):
            return {"laps": laps, "stints": stints, "weather": [], "race_control": []}

    monkeypatch.setattr(api, "OpenF1Client", FakeClient)
    monkeypatch.setattr(api, "load_model", lambda: None)
    with TestClient(api.app) as client:
        sessions = client.get("/api/sessions?year=2024&session_type=Race")
        assert sessions.status_code == 200
        assert sessions.json()["sessions"][0]["session_key"] == 2024123
        response = client.get("/api/sessions/2024123/drivers")
        assert response.status_code == 200
        driver = response.json()["drivers"][0]
        assert driver["name"] == "Example Driver"
        assert driver["current_lap"] == 5
        assert driver["forecast_input"]["recent_laps"] == [90.1, 90.2, 90.3, 90.4, 90.5]
