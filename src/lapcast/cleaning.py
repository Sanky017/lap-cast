"""Lap cleaning and stint/weather/control joins, with conservative control-event handling."""

from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

CONTROL_PATTERN = re.compile(r"\b(SAFETY CAR|SC|VSC|VIRTUAL SAFETY CAR|RED FLAG|RED-FLAG)\b", re.I)
RED_FLAG_PATTERN = re.compile(r"\b(RED|RED FLAG|RED-FLAG)\b", re.I)
CLEAR_PATTERN = re.compile(r"\b(CLEAR|GREEN FLAG|TRACK CLEAR|SAFETY CAR IN)\b", re.I)


def _frame(rows: list[dict[str, Any]] | pd.DataFrame | None) -> pd.DataFrame:
    if rows is None:
        return pd.DataFrame()
    return rows.copy() if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows)


def control_affected_laps(race_control: list[dict[str, Any]] | pd.DataFrame | None) -> set[int]:
    """Return known lap numbers inside control intervals.

    OpenF1 race-control events can lack lap_number. Such records are not guessed into
    lap ranges; this avoids silently deleting unrelated laps. This is a documented
    limitation and surfaced by the data-quality report in the caller.
    """
    controls = _frame(race_control)
    if controls.empty or "lap_number" not in controls:
        return set()
    events: list[tuple[int, bool]] = []
    for row in controls.to_dict("records"):
        lap = pd.to_numeric(row.get("lap_number"), errors="coerce")
        text = " ".join(str(row.get(key, "")) for key in ("category", "flag", "message"))
        if pd.isna(lap):
            continue
        flag = str(row.get("flag", ""))
        is_red_flag = RED_FLAG_PATTERN.search(flag) is not None or "RED FLAG" in text.upper()
        if CLEAR_PATTERN.search(text):
            events.append((int(lap), False))
        elif CONTROL_PATTERN.search(text) or is_red_flag:
            events.append((int(lap), True))
    events.sort(key=lambda item: item[0])
    affected: set[int] = set()
    active = False
    previous_lap: int | None = None
    for lap, is_control in events:
        if active and previous_lap is not None:
            affected.update(range(previous_lap, lap + 1))
        if is_control:
            affected.add(lap)
        active = is_control
        previous_lap = lap
    if active and previous_lap is not None:
        affected.add(previous_lap)
    return affected


def _attach_stints(laps: pd.DataFrame, stints: pd.DataFrame) -> pd.DataFrame:
    if stints.empty:
        return laps
    required = {"driver_number", "lap_start", "lap_end"}
    if not required.issubset(stints.columns):
        return laps
    pieces = []
    for _, stint in stints.iterrows():
        mask = (
            laps["driver_number"].astype(str).eq(str(stint["driver_number"]))
            & laps["lap_number"].between(
                pd.to_numeric(stint["lap_start"], errors="coerce"),
                pd.to_numeric(stint["lap_end"], errors="coerce"),
                inclusive="both",
            )
        )
        chunk = laps.loc[mask].copy()
        for column in stints.columns:
            if column not in {"session_key", "meeting_key"}:
                chunk[column] = stint[column]
        pieces.append(chunk)
    if not pieces:
        return laps.iloc[0:0].copy()
    return pd.concat(pieces, ignore_index=True).drop_duplicates(
        subset=[column for column in ("driver_number", "lap_number") if column in laps], keep="first"
    )


def _attach_weather(laps: pd.DataFrame, weather: pd.DataFrame) -> pd.DataFrame:
    if weather.empty or "date_start" not in laps or "date" not in weather:
        return laps
    weather = weather.copy()
    weather["_weather_time"] = pd.to_datetime(weather["date"], utc=True, errors="coerce")
    laps["_lap_time"] = pd.to_datetime(laps["date_start"], utc=True, errors="coerce")
    fields = [field for field in ("track_temperature", "air_temperature", "rainfall") if field in weather]
    if not fields or weather["_weather_time"].notna().sum() == 0:
        return laps.drop(columns=["_lap_time"], errors="ignore")
    right = weather.dropna(subset=["_weather_time"]).sort_values("_weather_time")
    left_valid = laps.loc[laps["_lap_time"].notna()].sort_values("_lap_time")
    left_missing = laps.loc[laps["_lap_time"].isna()].copy()
    if left_valid.empty:
        return laps.drop(columns=["_lap_time"], errors="ignore")
    merged = pd.merge_asof(
        left_valid,
        right[["_weather_time", *fields]],
        left_on="_lap_time",
        right_on="_weather_time",
        direction="backward",
        tolerance=pd.Timedelta("30min"),
    )
    if not left_missing.empty:
        for field in fields:
            left_missing[field] = np.nan
        merged = pd.concat([merged, left_missing], ignore_index=True, sort=False)
    return merged.drop(columns=["_lap_time", "_weather_time"], errors="ignore")


def clean_session(
    laps: list[dict[str, Any]] | pd.DataFrame,
    stints: list[dict[str, Any]] | pd.DataFrame | None = None,
    weather: list[dict[str, Any]] | pd.DataFrame | None = None,
    race_control: list[dict[str, Any]] | pd.DataFrame | None = None,
    session: dict[str, Any] | None = None,
    exclude_control: bool = True,
) -> pd.DataFrame:
    """Return cleaned lap rows with stint and weather context.

    Removes pit-in/out laps when corresponding flags are supplied, known
    safety-car/VSC/red-flag laps, invalid lap durations,
    and durations over 107% of the driver's stint median. Missing API columns are
    tolerated and produce a usable reduced frame rather than a parser crash.
    """
    frame = _frame(laps)
    if frame.empty:
        return frame
    for required in ("lap_number", "lap_duration"):
        if required not in frame:
            raise ValueError(f"laps response is missing required field: {required}")
    frame["lap_number"] = pd.to_numeric(frame["lap_number"], errors="coerce")
    frame["lap_duration"] = pd.to_numeric(frame["lap_duration"], errors="coerce")
    if "driver_number" not in frame:
        frame["driver_number"] = "unknown"
    for pit_field in ("is_pit_out_lap", "is_pit_in_lap"):
        if pit_field in frame:
            is_pit_lap = frame[pit_field].astype(str).str.lower().isin({"true", "1", "yes"})
            frame = frame.loc[~is_pit_lap].copy()
    frame = frame.loc[frame["lap_duration"].between(20.0, 300.0, inclusive="both")].copy()
    if frame.empty:
        return frame
    frame = _attach_stints(frame, _frame(stints))
    frame["stint_number"] = frame.get("stint_number", pd.Series(1, index=frame.index)).fillna(1)
    affected = control_affected_laps(race_control)
    frame["_safety_control_lap"] = frame["lap_number"].isin(affected)
    if exclude_control and affected:
        frame = frame.loc[~frame["_safety_control_lap"]].copy()
    group_columns = [column for column in ("driver_number", "stint_number") if column in frame]
    medians = frame.groupby(group_columns, dropna=False)["lap_duration"].transform("median")
    under_limit = frame["lap_duration"] <= 1.07 * medians
    if not exclude_control:
        under_limit |= frame["_safety_control_lap"]
    frame = frame.loc[under_limit].copy()
    frame["safety_control_lap"] = frame["_safety_control_lap"].astype(bool)
    frame = frame.drop(columns=["_safety_control_lap"], errors="ignore")
    if "tyre_age_at_start" in frame:
        start = pd.to_numeric(frame["lap_start"], errors="coerce") if "lap_start" in frame else 1
        age0 = pd.to_numeric(frame["tyre_age_at_start"], errors="coerce").fillna(0)
        frame["tyre_age"] = age0 + (frame["lap_number"] - start).clip(lower=0)
    else:
        frame["tyre_age"] = np.nan
    if "lap_start" in frame:
        frame["laps_into_stint"] = (frame["lap_number"] - pd.to_numeric(frame["lap_start"], errors="coerce") + 1).clip(lower=1)
    if "lap_end" in frame:
        frame["laps_remaining_proxy"] = (pd.to_numeric(frame["lap_end"], errors="coerce") - frame["lap_number"]).clip(lower=0)
    frame = _attach_weather(frame, _frame(weather))
    if session:
        frame["circuit_id"] = session.get("circuit_short_name", session.get("circuit_key", "unknown"))
        frame["session_key"] = session.get("session_key", frame.get("session_key", "unknown"))
        frame["meeting_key"] = session.get("meeting_key", frame.get("meeting_key", "unknown"))
    for field in ("track_temperature", "air_temperature", "rainfall"):
        if field not in frame:
            frame[field] = np.nan
    sort_columns = [column for column in ("driver_number", "lap_number") if column in frame]
    return frame.sort_values(sort_columns).reset_index(drop=True)
