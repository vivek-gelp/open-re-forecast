# open_meteo

## Purpose
Archived day-ahead weather forecasts at a point, for backtests only (free tier is non-commercial).

## Inputs
Open-Meteo Previous Runs API (`*_previous_day1`), fallback Historical Forecast API. Model ECMWF IFS 0.25.

## Outputs
`day_ahead_hourly(lat, lon, start, end)` -> (hourly frame of GHI W/m2, 100 m wind m/s, 2 m temp C in IST, method string). The method string says which API was used.

## How to run and test
Runs inside the backtest job; no unit tests hit the network.

## Depends on
requests, pandas.

## How it fails
HTTP 429: retried with backoff. Previous-runs gaps: falls back to historical-forecast and records it in summary.json; a fallback makes skill look better than it is.

## Data freshness
Archive back to about 2022 for ECMWF. Data CC BY 4.0; API free tier non-commercial. Never used by the live product.

## Owner and status
Claude. Active (M1), research only.
