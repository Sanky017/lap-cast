"""Cached, retrying OpenF1 API client with defensive schema checks."""

from __future__ import annotations

import hashlib
import json
import logging
import random
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

import requests

from lapcast.config import Settings

LOGGER = logging.getLogger(__name__)

# Required for the requested feature/cleaning flow; endpoint responses may omit fields.
EXPECTED_FIELDS: dict[str, set[str]] = {
    "sessions": {"session_key", "meeting_key", "circuit_short_name", "session_type"},
    "laps": {"session_key", "driver_number", "lap_number", "lap_duration", "is_pit_out_lap"},
    "stints": {
        "session_key", "driver_number", "stint_number", "compound", "tyre_age_at_start",
        "lap_start", "lap_end",
    },
    "weather": {"session_key", "date", "track_temperature", "air_temperature", "rainfall"},
    "race_control": {"session_key", "category", "flag", "lap_number", "message"},
}


class OpenF1Client:
    """OpenF1 reader. Cached responses are JSON arrays and remain usable offline."""

    def __init__(self, settings: Settings | None = None, session: requests.Session | None = None):
        self.settings = settings or Settings.from_env()
        self.session = session or requests.Session()
        self.settings.cache_dir.mkdir(parents=True, exist_ok=True)
        self.schema_warnings: list[str] = []
        self.skipped: list[dict[str, str]] = []
        self._last_request_at = 0.0

    @staticmethod
    def _cache_key(endpoint: str, params: dict[str, Any] | None) -> str:
        canonical = json.dumps({"endpoint": endpoint, "params": params or {}}, sort_keys=True)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def _cache_path(self, endpoint: str, params: dict[str, Any] | None) -> Path:
        safe_endpoint = endpoint.strip("/").replace("/", "_")
        return self.settings.cache_dir / f"{safe_endpoint}_{self._cache_key(endpoint, params)}.json"

    @staticmethod
    def _retry_after_seconds(value: str | None) -> float | None:
        if not value:
            return None
        try:
            return max(0.0, float(value))
        except ValueError:
            try:
                parsed = parsedate_to_datetime(value)
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
                return max(0.0, (parsed - datetime.now(timezone.utc)).total_seconds())
            except (TypeError, ValueError, OverflowError):
                return None

    def get(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        refresh: bool = False,
    ) -> list[dict[str, Any]]:
        """Read an endpoint, using the local cache unless refresh is explicitly requested."""
        endpoint = endpoint.strip("/")
        cache_path = self._cache_path(endpoint, params)
        if cache_path.exists() and not refresh:
            with cache_path.open("r", encoding="utf-8") as handle:
                payload = json.load(handle)
            if not isinstance(payload, list):
                raise ValueError(f"Cached OpenF1 response is not a list: {cache_path}")
            rows = [row for row in payload if isinstance(row, dict)]
            self._check_fields(endpoint, rows)
            return rows

        url = f"{self.settings.api_base_url.rstrip('/')}/{endpoint}"
        for attempt in range(self.settings.max_retries + 1):
            elapsed = time.monotonic() - self._last_request_at
            if self._last_request_at and elapsed < self.settings.polite_delay_seconds:
                time.sleep(self.settings.polite_delay_seconds - elapsed)
            try:
                response = self.session.get(
                    url, params=params or {}, timeout=self.settings.request_timeout_seconds
                )
                self._last_request_at = time.monotonic()
                if response.status_code == 429 or response.status_code >= 500:
                    if attempt >= self.settings.max_retries:
                        response.raise_for_status()
                    retry_after = self._retry_after_seconds(response.headers.get("Retry-After"))
                    delay = retry_after if retry_after is not None else (
                        self.settings.backoff_seconds * (2**attempt) + random.uniform(0.0, 0.25)
                    )
                    time.sleep(delay)
                    continue
                response.raise_for_status()
                payload = response.json()
                if not isinstance(payload, list):
                    raise ValueError(f"Expected JSON array from {url}, received {type(payload).__name__}")
                rows = [row for row in payload if isinstance(row, dict)]
                with cache_path.open("w", encoding="utf-8") as handle:
                    json.dump(rows, handle, ensure_ascii=False)
                self._check_fields(endpoint, rows)
                return rows
            except (requests.Timeout, requests.ConnectionError):
                self._last_request_at = time.monotonic()
                if attempt >= self.settings.max_retries:
                    raise
                time.sleep(self.settings.backoff_seconds * (2**attempt) + random.uniform(0.0, 0.25))
            except requests.HTTPError:
                raise
        raise RuntimeError(f"Unexpected retry exhaustion for endpoint {endpoint}")

    def _check_fields(self, endpoint: str, rows: list[dict[str, Any]]) -> None:
        expected = EXPECTED_FIELDS.get(endpoint)
        if not rows or expected is None:
            return
        observed = set().union(*(set(row) for row in rows))
        missing = sorted(expected - observed)
        if missing:
            note = f"{endpoint}: expected field(s) absent from response: {', '.join(missing)}"
            self.schema_warnings.append(note)
            LOGGER.warning(note)

    def fetch_sessions(
        self,
        year: int | None = None,
        refresh: bool = False,
    ) -> list[dict[str, Any]]:
        params = {"year": year} if year is not None else None
        return self.get("sessions", params, refresh=refresh)

    def fetch_session(
        self,
        session_key: int | str,
        refresh: bool = False,
        allow_partial: bool = False,
    ) -> dict[str, list[dict[str, Any]]]:
        """Fetch related endpoints; optionally keep laps if a context endpoint fails."""
        params = {"session_key": session_key}
        result: dict[str, list[dict[str, Any]]] = {}
        for endpoint in ("laps", "stints", "weather", "race_control"):
            try:
                result[endpoint] = self.get(endpoint, params, refresh=refresh)
            except Exception as exc:
                reason = f"{endpoint}: {type(exc).__name__}: {exc}"
                self.skipped.append({"session_key": str(session_key), "reason": reason})
                LOGGER.exception("OpenF1 %s fetch failed for session %s", endpoint, session_key)
                if not allow_partial:
                    return {}
                result[endpoint] = []
        if not result.get("laps"):
            self.skipped.append({"session_key": str(session_key), "reason": "laps: no rows returned"})
            return {}
        return result

    def fetch_season(
        self,
        year: int,
        session_type: str | None = "Race",
        max_sessions: int | None = None,
    ) -> tuple[list[dict[str, Any]], dict[str, dict[str, list[dict[str, Any]]]]]:
        """Download selected sessions and continue independently after failures.

        Defaults to Race sessions. Pass `session_type=None` for all session types.
        A missing type is recorded as skipped when a filter is requested.
        """
        all_sessions = self.fetch_sessions(year)
        sessions = []
        for session in all_sessions:
            observed_type = session.get("session_type")
            if session_type is not None and observed_type is None:
                self.skipped.append({
                    "session_key": str(session.get("session_key", "unknown")),
                    "reason": "session_type missing; cannot apply requested filter",
                })
                continue
            if session_type is None or str(observed_type).casefold() == session_type.casefold():
                sessions.append(session)
        if max_sessions is not None:
            sessions = sessions[:max(0, max_sessions)]

        collected: dict[str, dict[str, list[dict[str, Any]]]] = {}
        for session in sessions:
            key = session.get("session_key")
            if key is None:
                self.skipped.append({"session_key": "unknown", "reason": "session_key missing"})
                continue
            data = self.fetch_session(key)
            if data:
                collected[str(key)] = data
        return sessions, collected

    def skipped_report(self) -> str:
        if not self.skipped:
            return "Skipped sessions: none"
        lines = ["Skipped sessions:"]
        lines.extend(f"- {item['session_key']}: {item['reason']}" for item in self.skipped)
        return "\n".join(lines)
