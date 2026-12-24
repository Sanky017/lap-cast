# OpenF1 schema assumptions (verify against live responses)

LapCast expects the OpenF1 v1 endpoints `sessions`, `drivers`, `laps`, `stints`, `weather`, and `race_control`. The dashboard can import a session and prepare a driver's latest clean stint. The optional `drivers` response enriches the UI label; a numeric driver number remains the fallback. The client logs a warning when expected keys are absent and tolerates additional or missing optional keys. It does not claim that a field is guaranteed by the API.

Assumed fields from the requested project brief:

- `sessions`: `session_key`, `meeting_key`, `circuit_short_name`, and `session_type` (used for the default race-only download filter); `date_start` is used for chronological ordering when available.
- `drivers`: `session_key`, `driver_number`, `full_name`, and `name_acronym` for display labels; driver-name fields are optional.
- `laps`: `session_key`, `driver_number`, `lap_number`, `lap_duration`, `is_pit_out_lap`; `date_start` is additionally used for weather alignment.
- `stints`: `session_key`, `driver_number`, `stint_number`, `compound`, `tyre_age_at_start`, `lap_start`, `lap_end`
- `weather`: `session_key`, `date`, `track_temperature`, `air_temperature`, `rainfall`
- `race_control`: `session_key`, `category`, `flag`, `lap_number`, `message`

Cleaning assumption: control intervals are inferred from control/clear records with usable `lap_number`. An event lacking a lap number is not mapped to laps, because guessing an interval could delete valid observations. `lap_duration` is interpreted in seconds; the broad 20–300 second range rejects clearly invalid values. Pit-in laps are not part of the stated required schema; pit-out laps are excluded using `is_pit_out_lap`, and pit-in laps are also excluded when a response happens to supply `is_pit_in_lap`. The 107% threshold is calculated independently for each driver/stint after control and pit-out filtering.

Synthetic records carry `is_synthetic=True` and must never be presented as real telemetry or real-world performance evidence.
