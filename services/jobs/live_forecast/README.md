# live_forecast

## Purpose
Twice a day: fetch the latest ECMWF IFS, ECMWF AIFS and NOAA GFS runs, forecast 15-min solar and wind for every state for today, D+1 and D+2 (IST), blend the models and write the site/API data.

## Inputs
data/sources/ecmwf_open, data/sources/gfs, layers/state_points, layers/state_capacity, layers/weather_points, features/live_state.

## Outputs
`site-data/forecast/latest.json` (contract `state-forecast/v1`) and `site-data/forecast/history/<issue>.json`, kept on the `live-data` branch so every issued forecast can be scored later. It also writes weather grids `site-data/grids/<region>/<model>.npz` for India and Europe, served by `weather/v1` and `/mcp`. A grid failure is logged (`<model> <region> grid FAILED`, `gfs eu fetch FAILED`) and never drops a model from the state forecast.

## How to run and test
GitHub Actions workflow `live` (08:30 and 20:30 UTC, after the 00Z and 12Z runs land), or `python -m services.jobs.live_forecast.run --out site-data`.

## Depends on
The folders above; network to data.ecmwf.int and nomads.ncep.noaa.gov.

## How it fails
A failed model is listed in `models_failed` and left out; the job fails only if all fail. Check the workflow log first; raw GRIB files are kept per run with a manifest.

## Data freshness
After each ECMWF run: 00Z about 07:35 UTC, 12Z about 19:35 UTC. Several GitHub crons plus a Vercel cron start it; a guard skips runs already made.

## Owner and status
Claude. Active (M2).
