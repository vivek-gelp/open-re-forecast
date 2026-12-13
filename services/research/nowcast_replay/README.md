# nowcast_replay

## Purpose
Milestone 3: replay the 0-6 h solar nowcast on past cloudy periods (monsoon Jul-Aug 2025, winter fog Dec 2025-Jan 2026) and measure error and ramp warning rate by lead time, against the day-ahead NWP forecast.

## Inputs
Open-Meteo satellite radiation archive (Himawari-9, research use) and previous-runs ECMWF IFS at each state's solar cluster points.

## Outputs
`scores_<state>_<window>.csv` (per lead 15 min..6 h: NMAE and ramp hit rate for nwp, persist, blend), `summary.json`.

## How to run and test
`spike` workflow with job `services.research.nowcast_replay.run` on an `m3-*` branch. Unit tests for the model live in `features/nowcast`.

## Depends on
data/sources/open_meteo, layers/state_points, layers/weather_points, features/nowcast, features/accuracy.

## How it fails
Satellite truth is itself an estimate, not metered output; this replay measures the cloud signal, not state MW. A failed state/window is recorded in summary.json.

## Data freshness
n/a: one-off study (decision 0010).

## Owner and status
Claude. Active (M3).
