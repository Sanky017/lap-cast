"""Deterministic, explicitly synthetic race data and an offline fake OpenF1 client."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np

from lapcast.cleaning import clean_session


@dataclass
class SyntheticRace:
    """All tables for one synthetic race. These rows are not real F1 telemetry."""

    session: dict[str, Any]
    laps: list[dict[str, Any]]
    stints: list[dict[str, Any]]
    weather: list[dict[str, Any]]
    race_control: list[dict[str, Any]]
    is_synthetic: bool = True


def generate_synthetic_race(
    race_id: int = 1,
    drivers: int = 4,
    total_laps: int = 36,
    seed: int = 42,
    safety_car_laps: tuple[int, ...] = (16, 17),
) -> SyntheticRace:
    """Generate predictable tyre degradation, noise, a pit-out and SC event."""
    if drivers < 1 or total_laps < 8:
        raise ValueError("drivers must be >= 1 and total_laps must be >= 8")
    rng = np.random.default_rng(seed + race_id)
    session_key = 900000 + race_id
    start_time = datetime(2024, 1, 1, tzinfo=timezone.utc) + timedelta(days=race_id)
    session = {
        "session_key": session_key,
        "meeting_key": 800000 + race_id,
        "circuit_short_name": f"SYNTH-{race_id:02d}",
        "session_name": "Synthetic Race",
        "session_type": "Race",
        "date_start": start_time.isoformat(),
        "is_synthetic": True,
    }
    laps: list[dict[str, Any]] = []
    stints: list[dict[str, Any]] = []
    for driver_idx in range(drivers):
        driver = str(1 + driver_idx)
        pit_lap = total_laps // 2 + 1
        bounds = [(1, pit_lap - 1, "MEDIUM"), (pit_lap, total_laps, "HARD")]
        driver_offset = float(driver_idx) * 0.13
        for stint_no, (lap_start, lap_end, compound) in enumerate(bounds, start=1):
            age_at_start = 0 if stint_no == 1 else 1
            stints.append({
                "session_key": session_key, "driver_number": driver, "stint_number": stint_no,
                "compound": compound, "tyre_age_at_start": age_at_start,
                "lap_start": lap_start, "lap_end": lap_end,
            })
            for lap_number in range(lap_start, lap_end + 1):
                age = age_at_start + lap_number - lap_start
                sc_slowdown = 11.0 if lap_number in safety_car_laps else 0.0
                duration = 88.0 + driver_offset + 0.055 * age + 0.0015 * age**2
                duration += sc_slowdown + float(rng.normal(0, 0.12))
                if lap_number == lap_start and stint_no > 1:
                    duration += 0.6
                date_start = start_time + timedelta(minutes=lap_number * 1.6)
                laps.append({
                    "session_key": session_key, "driver_number": driver,
                    "lap_number": lap_number, "lap_duration": round(duration, 4),
                    "is_pit_out_lap": bool(lap_number == lap_start and stint_no > 1),
                    "date_start": date_start.isoformat(),
                })
    weather = []
    for minute in range(0, total_laps * 2, 5):
        weather.append({
            "session_key": session_key,
            "date": (start_time + timedelta(minutes=minute)).isoformat(),
            "track_temperature": 34.0 + 0.03 * minute,
            "air_temperature": 25.0 + 0.01 * minute,
            "rainfall": 0.0,
        })
    controls = []
    if safety_car_laps:
        controls = [
            {"session_key": session_key, "lap_number": min(safety_car_laps), "category": "SafetyCar", "flag": "", "message": "SAFETY CAR DEPLOYED"},
            {"session_key": session_key, "lap_number": max(safety_car_laps) + 1, "category": "Flag", "flag": "GREEN", "message": "TRACK CLEAR"},
        ]
    return SyntheticRace(session, laps, stints, weather, controls)


class FakeOpenF1Client:
    """Tiny network-free drop-in fixture exposing the same fetch methods."""

    def __init__(self, races: list[SyntheticRace] | None = None):
        self.races = races or [generate_synthetic_race()]
        self.skipped: list[dict[str, str]] = []

    def fetch_sessions(self, year: int | None = None) -> list[dict[str, Any]]:
        return [race.session.copy() for race in self.races]

    def fetch_season(
        self,
        year: int | None = None,
        session_type: str | None = "Race",
        max_sessions: int | None = None,
    ) -> tuple[list[dict[str, Any]], dict[str, dict[str, list[dict[str, Any]]]]]:
        sessions = [
            session for session in self.fetch_sessions(year)
            if session_type is None or str(session.get("session_type", "")).casefold() == session_type.casefold()
        ]
        if max_sessions is not None:
            sessions = sessions[:max(0, max_sessions)]
        payloads = {}
        for session in sessions:
            key = str(session["session_key"])
            payloads[key] = self.fetch_session(key)
        return sessions, payloads

    def fetch_session(self, session_key: int | str) -> dict[str, list[dict[str, Any]]]:
        for race in self.races:
            if str(race.session["session_key"]) == str(session_key):
                return {
                    "laps": list(race.laps), "stints": list(race.stints),
                    "weather": list(race.weather), "race_control": list(race.race_control),
                }
        self.skipped.append({"session_key": str(session_key), "reason": "not in fake fixture"})
        return {}


def synthetic_feature_table(races: list[SyntheticRace] | None = None, lag_count: int = 5):
    """Convenience loader for later evaluation code; output explicitly marks source."""
    import pandas as pd

    from lapcast.features import build_features

    races = races or [generate_synthetic_race(race_id=i) for i in range(1, 5)]
    tables = []
    for race in races:
        clean = clean_session(
            race.laps, race.stints, race.weather, race.race_control, race.session
        )
        features, target = build_features(clean, lag_count=lag_count)
        frame = features.copy()
        frame["target_delta"] = target.to_numpy()
        frame["race_id"] = race.session["session_key"]
        frame["is_synthetic"] = True
        tables.append(frame)
    return pd.concat(tables, ignore_index=True) if tables else pd.DataFrame()
