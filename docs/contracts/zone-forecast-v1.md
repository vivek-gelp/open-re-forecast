# zone-forecast/v1 (served to power-paper-trade and anyone else)

Hourly wind (onshore, offshore) and solar generation forecasts, in MW, for European zones for the next local day: the delivery day of the day-ahead auction that closes at 12:00 CET. Issued once a day from the 00Z runs of ECMWF IFS, ECMWF AIFS and NOAA GFS (blended), normally by about 08:15 UTC. `models` lists the weather models used that day and `models_left_out` any whose newest run was not that 00Z run.

`GET https://open-re-forecast.vercel.app/v1/zone-forecast[?zone=DE,FR][&all_hours=1][&run=YYYY-MM-DD]` (also `/v1/forecast?zone=...`; MCP tool `get_zone_forecast`). Open, no token, cached 5 minutes.

Zones: DE (Germany, the German part of DE-LU; `DE-LU` is accepted), FR, NL, BE, AT, CH, CZ, PL, HU, DK. SI (Slovenia) is configured but not served: its solar model did not beat persistence (decision 0017). A zone missing from a response had no trained model or failed that day (`zones_failed`).

```
{
  "contract": "zone-forecast/v1",
  "model_version": "zone-ws-1.0",
  "issue_time": "2026-12-13T08:04:11+00:00",      // when our job ran
  "run": "2026-12-13T00:00:00+00:00",             // ECMWF run used
  "source", "licence": "CC BY 4.0", "attribution", "method",
  "zones": {
    "DE": {
      "name": "Germany", "tz": "Europe/Berlin", "note": "...",
      "delivery_day": "2026-12-14",               // local date
      "delivery_day_hours": 24,                   // 23 or 25 on clock-change days
      "models_used": {"wind_onshore": ["ifs", "aifs"], ...},
      "installed_mw": {"wind_onshore": {"mw": 64000, "as_of": "2026-11-01"}, ...},
      "backtest": {"wind_onshore": {"ours": {"mae_mw", "nmae_pct_of_capacity", "bias_mw", "rmse_mw"}, "persistence": {...},
                                    "tso": {...}, "skill_vs_persistence_pct", "skill_vs_tso_pct"}, ...},
      "trained": {"wind_onshore": {"from", "to", "hours"}, ...},
      "hourly": {
        "time": ["2026-12-13T23:00:00+00:00", ...],   // UTC hour starts
        "wind_onshore_mw": [...], "wind_offshore_mw": [...], "solar_mw": [...],
        "wind_total_mw": [...], "wind_solar_total_mw": [...]
      }
    }
  }
}
```

- MW is the mean over the hour starting at `time`. By default only the delivery day's hours are returned; `all_hours=1` returns every hour the run covers (21 to 47 h after it) plus an `in_delivery_day` list.
- `models` lists the weather models in this issue, `models_trained` those the zone models were trained on. `partial_blend: true` marks an early issue made before every model's 00Z run was out (GFS lands about 05:00 UTC, AIFS 05:50, IFS 07:35); the backtest figures in the response are for the full blend. Each zone's `models_used` says the same per technology. A later issue for the same run replaces it, before the gate.
- `run=YYYY-MM-DD` returns the 00Z forecast of that date exactly as it was issued (the last 90 runs are kept; 404 names the first and last kept run). `?runs=1` lists them. Past forecasts are never recomputed, so a user can score them, or backtest a strategy on them, without look-ahead.
- Technologies a zone does not have (no offshore wind in AT, for example) are absent.
- After a 12Z run no new zone forecast is made; the morning's stays until the next 00Z run.
- Honest past forecasts for backtests (walk-forward, each month forecast by a model fitted only on earlier months): `out/backtest/<zone>_<tech>.parquet` from the training job on the `spike-results` branch; to be served at `/v1/zone-forecast/history` once the format settles.

Licence: our forecasts are CC BY 4.0. Inputs: ECMWF open data (CC BY 4.0) and NOAA GFS (US public domain) for weather; Energy-Charts (Fraunhofer ISE, CC BY 4.0) for the actuals and capacity the models are trained on. Commercial and trading use is allowed with attribution. No Open-Meteo data is used anywhere in this chain.

Status: v1, 13 Dec 2026 (decision 0017).

## History: `GET /v1/zone-forecast/history?zone=DE[&from=YYYY-MM-DD][&to=YYYY-MM-DD]`

Our past day-ahead forecasts for one zone, hour by hour, for training and honest backtests. Open, cached 15 minutes, at most 400 days per call (default: the last 400 days).

```json
{"contract": "zone-forecast/v1", "view": "history", "zone": "DE", "hindcast_model_version": "zone-ws-1.0",
 "hindcast_method": "walk-forward: ...", "hindcast_from": "2025-03-31T22:00Z", "first_issued": "2026-12-13T23:00Z",
 "hourly": {"time": ["2025-03-31T22:00Z", "..."], "kind": ["hindcast", "...", "issued"],
            "wind_onshore_mw": [12345, "..."], "wind_offshore_mw": [...], "solar_mw": [...]}}
```

- `kind: "hindcast"` hours come from the walk-forward backtest: for each delivery day, what the model said from that day's archived 00Z weather runs, fitted only on earlier months, with installed capacity as known a month earlier. Delivery-day hours only.
- `kind: "issued"` hours are the forecasts actually published (the latest issue of each 00Z run, which is before the gate). They replace hindcast hours where both exist.
- A technology that did not exist yet (e.g. Poland's offshore wind before 2026) is `null`; count it as zero in totals.
- No actuals are served (they are Energy-Charts' to publish).
