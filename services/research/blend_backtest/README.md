# blend_backtest

## Purpose
Backtest the multi-model weather blend (ECMWF IFS, ECMWF AIFS, DWD ICON, NOAA GFS) for day-ahead daily state solar+wind energy in RJ, GJ, TN, against each model alone, an equal-weight blend and persistence.

## Inputs
RE-FUSED panel; Open-Meteo previous-runs archive per model (research use only); `layers/state_points`.

## Outputs
`scores.csv` (every state, window, tech, forecast), `held_out_skill_re.csv`, `weights.csv` (daily blend weights), `daily.csv`, `weather_log.json` (which model names worked per point), `weather/*.parquet` (fetched weather, reusable), `summary.json`.

## How to run and test
GitHub Actions `spike` workflow (default job), or `python -m services.research.blend_backtest.run --out out`. Smoke test: `python -m pytest services/research/blend_backtest`.

## Depends on
data/sources/re_fused, data/sources/open_meteo, layers/state_points, features/day_ahead, features/blend, features/accuracy, services/research/backtest (shared windows and rules).

## How it fails
A model name Open-Meteo does not serve is skipped and logged in weather_log.json; the blend uses the models that returned data. One state failing does not stop the others.

## Data freshness
n/a: one-off study (decision 0008).

## Owner and status
Claude. Active (M2).
