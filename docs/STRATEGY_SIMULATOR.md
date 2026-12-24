# LapCast pit-window scenario endpoint

`POST /strategy` is a lightweight **scenario calculator**, not a race strategy optimizer. It compares modeled current-stint lap-time quantiles with explicitly supplied assumptions for a stop and a fresh tyre. It does not learn pit-loss time or the fresh-tyre pace offset from the OpenF1 data.

For forecast horizon `H` and a candidate pit after `k` laps:

- current-tyre cost uses the forecast quantiles for laps `0..k-1`;
- the scenario adds one user-supplied `pit_loss_seconds`;
- remaining laps use `stint_baseline + fresh_tyre_delta_seconds + degradation_per_lap * new_tyre_age`;
- `risk_quantile` selects p10, p50, or p90 total cost for ranking candidates;
- a no-stop-within-horizon alternative is included.

The endpoint returns each scenario's p10/p50/p90 summed time and the selected action. The fresh-tyre part is deterministic in this prototype; forecast quantiles are summed without a joint lap-time trajectory model. It ignores traffic, rival strategies, fuel, weather evolution, compound availability, safety-car probability, overtaking, undercut/overcut interactions, and future beyond the requested horizon. The chosen scenario is **not** an operational recommendation.

Example CMD request (values below are illustrative assumptions, not measured pit loss or tyre behavior):

```cmd
curl.exe -X POST http://127.0.0.1:8000/strategy -H "Content-Type: application/json" -d "{\"forecast\":{\"recent_laps\":[90.8,90.9,91.0],\"stint_baseline\":90.5,\"horizon\":3,\"tyre_age\":12,\"stint_number\":2,\"lap_number\":22,\"compound\":\"MEDIUM\",\"circuit_id\":\"Example\"},\"pit_loss_seconds\":22.0,\"fresh_tyre_delta_seconds\":-1.0,\"fresh_tyre_degradation_seconds_per_lap\":0.05,\"risk_quantile\":\"p50\"}"
```

Replace the scenario parameters with defensible track/session-specific values before interpreting a result.
