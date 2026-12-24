from __future__ import annotations

import json

import pandas as pd

from lapcast.cleaning import clean_session, control_affected_laps
from lapcast.config import Settings
from lapcast.features import build_features
from lapcast.openf1 import OpenF1Client
from lapcast.synthetic import FakeOpenF1Client, generate_synthetic_race


def test_synthetic_client_and_cleaning_are_offline_and_tagged():
    race = generate_synthetic_race(seed=10)
    fake = FakeOpenF1Client([race])
    session = fake.fetch_sessions()[0]
    payload = fake.fetch_session(session["session_key"])
    assert race.is_synthetic is True
    assert payload["laps"]
    sessions, downloaded = fake.fetch_season(2024)
    assert sessions[0]["session_type"] == "Race"
    assert str(session["session_key"]) in downloaded
    cleaned = clean_session(
        payload["laps"], payload["stints"], payload["weather"],
        payload["race_control"], session,
    )
    assert not cleaned.empty
    assert cleaned["session_key"].nunique() == 1
    assert not cleaned["lap_number"].isin({16, 17}).any()
    assert "tyre_age" in cleaned
    assert "track_temperature" in cleaned


def test_control_ranges_only_use_known_lap_numbers():
    controls = [
        {"lap_number": 4, "message": "VSC DEPLOYED"},
        {"lap_number": 6, "message": "TRACK CLEAR"},
        {"message": "RED FLAG"},
    ]
    assert control_affected_laps(controls) == {4, 5, 6}


def test_features_are_causal_and_targets_use_stint_baseline():
    frame = pd.DataFrame({
        "driver_number": [1, 1, 1], "stint_number": [1, 1, 1],
        "lap_number": [1, 2, 3], "lap_duration": [90.0, 90.4, 91.0],
        "compound": ["MEDIUM"] * 3, "tyre_age": [0, 1, 2], "circuit_id": ["X"] * 3,
    })
    x, y = build_features(frame, lag_count=2)
    assert list(y.round(2)) == [0.0, 0.4, 1.0]
    assert pd.isna(x.loc[0, "lap_time_lag_1"])
    assert x.loc[1, "lap_time_lag_1"] == 90.0
    assert x.loc[2, "lap_time_lag_2"] == 90.0
    assert x.loc[1, "compound_medium"] == 1.0


def test_openf1_cache_reads_json_without_network(tmp_path):
    settings = Settings(cache_dir=tmp_path, polite_delay_seconds=0)
    client = OpenF1Client(settings=settings)
    path = client._cache_path("sessions", {"year": 2024})
    path.write_text(json.dumps([{"session_key": 1}]), encoding="utf-8")
    assert client.get("sessions", {"year": 2024}) == [{"session_key": 1}]


def test_openf1_refresh_bypasses_cache(tmp_path):
    class Response:
        status_code = 200
        headers = {}

        def json(self):
            return [{"session_key": 2}]

        def raise_for_status(self):
            return None

    class Session:
        calls = 0

        def get(self, url, params=None, timeout=None):
            self.calls += 1
            return Response()

    settings = Settings(cache_dir=tmp_path, polite_delay_seconds=0)
    network = Session()
    client = OpenF1Client(settings=settings, session=network)
    path = client._cache_path("sessions", {"year": 2024})
    path.write_text(json.dumps([{"session_key": 1}]), encoding="utf-8")
    assert client.get("sessions", {"year": 2024}, refresh=True) == [{"session_key": 2}]
    assert network.calls == 1


def test_stint_attach_and_outlier_filter():
    laps = [
        {"driver_number": 1, "lap_number": i, "lap_duration": value, "is_pit_out_lap": False}
        for i, value in enumerate([90, 90.2, 90.1, 120], start=1)
    ]
    stints = [{"driver_number": 1, "stint_number": 1, "lap_start": 1, "lap_end": 4,
               "compound": "SOFT", "tyre_age_at_start": 0}]
    clean = clean_session(laps, stints)
    assert 4 not in set(clean["lap_number"])
    assert set(clean["compound"]) == {"SOFT"}
