"""Optional FastAPI app exposing forecasts and a transparent pit-window scenario."""

from __future__ import annotations

import pickle
from contextlib import asynccontextmanager
from typing import Literal

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from lapcast.cleaning import clean_session
from lapcast.config import Settings
from lapcast.dashboard import DASHBOARD_HTML
from lapcast.openf1 import OpenF1Client
from lapcast.strategy import simulate_pit_window

MODEL_PATH = Settings.from_env().model_path
_model = None
_model_error: str | None = None


def load_model() -> None:
    global _model, _model_error
    if not MODEL_PATH.exists():
        _model = None
        _model_error = f"Model artifact not found: {MODEL_PATH}"
        return
    try:
        suffix = MODEL_PATH.suffix.lower()
        if suffix == ".pkl":
            with MODEL_PATH.open("rb") as handle:
                _model = pickle.load(handle)  # Only load trusted local artifacts.
        elif suffix == ".pt":
            import torch

            _model = torch.load(MODEL_PATH, map_location="cpu", weights_only=False)
        else:
            raise ValueError("Supported model artifacts are .pkl and .pt")
        _model_error = None
    except Exception as exc:
        _model = None
        _model_error = f"{type(exc).__name__}: {exc}"


@asynccontextmanager
async def lifespan(_: FastAPI):
    load_model()
    yield


app = FastAPI(title="LapCast", version="0.2.0", lifespan=lifespan)


class ForecastRequest(BaseModel):
    recent_laps: list[float] = Field(
        min_length=1,
        max_length=20,
        description="Completed lap times in chronological order",
    )
    stint_baseline: float = Field(gt=0, description="Observed first clean lap time for this stint")
    horizon: Literal[1, 3, 5] = 3
    tyre_age: float = Field(default=1, ge=0)
    stint_number: float = Field(default=1, ge=1)
    lap_number: float = Field(default=1, ge=1)
    laps_remaining_proxy: float = Field(default=0, ge=0)
    compound: str = "UNKNOWN"
    circuit_id: str = "unknown"
    track_temperature: float | None = None
    air_temperature: float | None = None
    rainfall: float | None = None


class StrategyRequest(BaseModel):
    forecast: ForecastRequest
    pit_loss_seconds: float = Field(ge=0, description="Assumed total time lost to one stop")
    fresh_tyre_delta_seconds: float = Field(
        description="Scenario pace offset from the stint baseline; negative means faster"
    )
    fresh_tyre_degradation_seconds_per_lap: float = Field(default=0.05, ge=0)
    risk_quantile: Literal["p10", "p50", "p90"] = "p50"


def _feature_row(request: ForecastRequest) -> pd.DataFrame:
    settings = Settings.from_env()
    row: dict[str, object] = {
        "tyre_age": request.tyre_age,
        "stint_number": request.stint_number,
        "lap_number": request.lap_number,
        "stint_baseline": request.stint_baseline,
        "laps_remaining_proxy": request.laps_remaining_proxy,
        "track_temperature": request.track_temperature,
        "air_temperature": request.air_temperature,
        "rainfall": request.rainfall,
        "circuit_id": request.circuit_id,
    }
    compound = request.compound.upper()
    for name in ("SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET"):
        row[f"compound_{name.lower()}"] = float(compound == name)
    history = list(request.recent_laps)[::-1]
    for lag in range(1, settings.lag_count + 1):
        row[f"lap_time_lag_{lag}"] = history[lag - 1] if lag <= len(history) else np.nan
    return pd.DataFrame([row])


def _fallback(request: ForecastRequest) -> np.ndarray:
    """Transparent last-lap fallback with a fixed, uncalibrated 0.25 s half-width."""
    last_delta = float(request.recent_laps[-1]) - request.stint_baseline
    output = np.empty((request.horizon, 3), dtype=float)
    for index in range(request.horizon):
        point = request.stint_baseline + last_delta
        output[index] = [point - 0.25, point, point + 0.25]
    return output


def _forecast_quantiles(request: ForecastRequest) -> tuple[np.ndarray, str]:
    if any(not np.isfinite(value) or value <= 0 for value in request.recent_laps):
        raise HTTPException(status_code=422, detail="recent_laps must be finite positive seconds")
    frame = _feature_row(request)
    if _model is None:
        return _fallback(request), "persistence_fallback_uncalibrated"
    try:
        if request.horizon > int(getattr(_model, "horizon", request.horizon)):
            raise ValueError("Loaded model was not trained for the requested horizon")
        raw = _model.predict(frame)
        prediction = (
            np.asarray(raw, dtype=float)[0, : request.horizon, :]
            + request.stint_baseline
        )
        return np.sort(prediction, axis=1), "model"
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Model inference failed: {type(exc).__name__}: {exc}",
        ) from exc


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_loaded": _model is not None,
        "model_path": str(MODEL_PATH),
        "model_error": _model_error,
    }


@app.get("/api/sessions")
def list_openf1_sessions(
    year: int = Query(2024, ge=2023, le=2035),
    session_type: Literal["Race", "Qualifying", "Practice", "Sprint", "all"] = "Race",
    refresh: bool = False,
):
    """List public OpenF1 sessions, reusing the local cache unless refresh=true."""
    client = OpenF1Client(Settings.from_env())
    try:
        sessions = client.fetch_sessions(year=year, refresh=refresh)
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Could not load OpenF1 sessions: {type(exc).__name__}: {exc}",
        ) from exc
    if session_type != "all":
        sessions = [
            item for item in sessions
            if str(item.get("session_type", "")).casefold() == session_type.casefold()
        ]
    sessions.sort(key=lambda item: str(item.get("date_start", "")), reverse=True)
    return {
        "year": year,
        "session_type": session_type,
        "source": "openf1",
        "refresh_requested": refresh,
        "sessions": [
            {
                "session_key": item.get("session_key"),
                "meeting_key": item.get("meeting_key"),
                "session_name": item.get("session_name", item.get("session_type", "Session")),
                "session_type": item.get("session_type", "Unknown"),
                "circuit": item.get("circuit_short_name", "Unknown circuit"),
                "country": item.get("country_name", ""),
                "date_start": item.get("date_start", ""),
                "date_end": item.get("date_end", ""),
            }
            for item in sessions
            if item.get("session_key") is not None
        ],
    }


@app.get("/api/sessions/{session_key}/drivers")
def list_session_drivers(session_key: int, refresh: bool = False):
    """Return usable latest-stint inputs for each driver in an OpenF1 session."""
    client = OpenF1Client(Settings.from_env())
    driver_warning = None
    try:
        sessions = client.get("sessions", {"session_key": session_key}, refresh=refresh)
        if not sessions:
            raise HTTPException(status_code=404, detail="OpenF1 session was not found")
        session = sessions[0]
        payload = client.fetch_session(session_key, refresh=refresh, allow_partial=True)
        if not payload or not payload.get("laps"):
            raise HTTPException(
                status_code=502,
                detail="No lap data is available for this session yet. Try refresh or choose another session.",
            )
        clean = clean_session(
            payload.get("laps", []),
            payload.get("stints", []),
            payload.get("weather", []),
            payload.get("race_control", []),
            session,
            exclude_control=True,
        )
        try:
            driver_records = client.get("drivers", {"session_key": session_key}, refresh=refresh)
        except Exception as exc:
            driver_records = []
            driver_warning = f"Driver names unavailable: {type(exc).__name__}: {exc}"
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Could not prepare OpenF1 lap data: {type(exc).__name__}: {exc}",
        ) from exc

    if clean.empty:
        raise HTTPException(
            status_code=422,
            detail="No clean, usable laps were found for this session.",
        )
    names = {
        str(item.get("driver_number")): {
            "name": item.get("full_name") or item.get("name_acronym") or f"Driver {item.get('driver_number')}",
            "acronym": item.get("name_acronym", ""),
        }
        for item in driver_records
        if item.get("driver_number") is not None
    }
    clean = clean.copy()
    clean["driver_number"] = clean["driver_number"].astype(str)
    drivers = []
    for driver_number, driver_laps in clean.groupby("driver_number", dropna=False):
        stints = list(driver_laps.groupby("stint_number", dropna=False))
        if not stints:
            continue
        _, latest_stint = max(
            stints,
            key=lambda item: pd.to_numeric(item[1]["lap_number"], errors="coerce").max(),
        )
        latest_stint = latest_stint.sort_values("lap_number")
        recent = latest_stint.tail(5)
        current = latest_stint.iloc[-1]
        if recent.empty:
            continue

        def finite_float(value, default=0.0):
            try:
                result = float(value)
            except (TypeError, ValueError):
                return default
            return result if np.isfinite(result) else default

        driver_info = names.get(str(driver_number), {})
        baseline = finite_float(latest_stint.iloc[0]["lap_duration"])
        request_values = {
            "recent_laps": [finite_float(value) for value in recent["lap_duration"].tolist()],
            "stint_baseline": baseline,
            "horizon": 3,
            "tyre_age": finite_float(current.get("tyre_age", 0)),
            "stint_number": max(1, finite_float(current.get("stint_number", 1), 1)),
            "lap_number": max(1, finite_float(current.get("lap_number", 1), 1)),
            "laps_remaining_proxy": finite_float(current.get("laps_remaining_proxy", 0)),
            "compound": str(current.get("compound", "UNKNOWN")),
            "circuit_id": str(session.get("circuit_short_name", "unknown")),
            "track_temperature": finite_float(current.get("track_temperature"), None),
            "air_temperature": finite_float(current.get("air_temperature"), None),
            "rainfall": finite_float(current.get("rainfall"), None),
        }
        drivers.append(
            {
                "driver_number": str(driver_number),
                "name": driver_info.get("name", f"Driver {driver_number}"),
                "acronym": driver_info.get("acronym", ""),
                "current_lap": int(finite_float(current.get("lap_number", 0))),
                "stint_number": int(finite_float(current.get("stint_number", 1), 1)),
                "compound": request_values["compound"],
                "clean_laps_available": int(len(latest_stint)),
                "forecast_input": request_values,
            }
        )
    drivers.sort(key=lambda item: (item["current_lap"], item["driver_number"]), reverse=True)
    return {
        "session": {
            "session_key": session_key,
            "session_name": session.get("session_name", session.get("session_type", "Session")),
            "session_type": session.get("session_type", "Unknown"),
            "circuit": session.get("circuit_short_name", "Unknown circuit"),
            "date_start": session.get("date_start", ""),
        },
        "source": "openf1",
        "refresh_requested": refresh,
        "clean_laps": int(len(clean)),
        "drivers": drivers,
        "data_warnings": [
            *client.schema_warnings,
            *(item["reason"] for item in client.skipped),
            *([driver_warning] if driver_warning else []),
        ],
    }


@app.get("/", response_class=HTMLResponse)
def index():
    return DASHBOARD_HTML


@app.post("/forecast")
def forecast(request: ForecastRequest):
    prediction, source = _forecast_quantiles(request)
    forecasts = [
        {
            "step": index + 1,
            "p10_seconds": float(values[0]),
            "p50_seconds": float(values[1]),
            "p90_seconds": float(values[2]),
        }
        for index, values in enumerate(prediction)
    ]
    return {
        "forecast": forecasts,
        "interval_note": "p10/p50/p90 are estimates; review held-out calibration before operational use.",
        "source": source,
        "model_name": (
            getattr(_model, "name", type(_model).__name__)
            if _model is not None
            else "persistence_fallback"
        ),
        "training_data_is_synthetic": (
            getattr(_model, "training_data_is_synthetic", None)
            if _model is not None
            else None
        ),
        "interval_calibrated": bool(
            _model is not None and getattr(_model, "calibrator", None) is not None
        ),
        "calibration_margin_seconds": (
            getattr(_model.calibrator, "margins_seconds", None).tolist()
            if _model is not None and getattr(_model, "calibrator", None) is not None
            else None
        ),
    }


@app.post("/strategy")
def strategy(request: StrategyRequest):
    """Return a transparent, assumption-based pit timing scenario comparison."""
    forecast_result = forecast(request.forecast)
    forecast_rows = forecast_result["forecast"]
    quantiles = np.asarray(
        [
            [row["p10_seconds"], row["p50_seconds"], row["p90_seconds"]]
            for row in forecast_rows
        ],
        dtype=float,
    )
    result = simulate_pit_window(
        quantiles,
        stint_baseline_seconds=request.forecast.stint_baseline,
        pit_loss_seconds=request.pit_loss_seconds,
        fresh_tyre_delta_seconds=request.fresh_tyre_delta_seconds,
        fresh_tyre_degradation_seconds_per_lap=request.fresh_tyre_degradation_seconds_per_lap,
        risk_quantile=request.risk_quantile,
    )
    result["pace_forecast_source"] = forecast_result["source"]
    return result
