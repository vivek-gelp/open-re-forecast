# zone_scoring

## Purpose
Public daily accuracy for the European zone wind and solar forecasts: each issued forecast is scored once its delivery day has ended, against Energy-Charts actuals, persistence and the TSOs' own day-ahead forecast.

## Inputs
`forecast/zones/history/<run>.json` on the `live-data` branch (written by the `live` job); hourly actuals and TSO forecasts from `data/sources/energy_charts`.

## Outputs
On `live-data`: `scores/zones/daily/<zone>/<day>.json` (per series: MAE, bias, energy, baselines) and `scores/zones.json` (contract zone-scores/v1: rolling 7- and 30-day nMAE as % of installed capacity and skill vs persistence and TSO). The site serves the summary at `/v1/scores?zone=DE` and MCP `get_accuracy` with `zone`. Only our error figures are published, never the Energy-Charts series.

## How to run and test
`python -m pytest -q services/jobs/zone_scoring`. In production it runs inside the `truth` workflow (06:30 and 12:30 UTC) after the India scores: `python -m services.jobs.zone_scoring.run --data <live-data checkout>`.

## Depends on
data/sources/energy_charts, layers/zones.

## How it fails
A day whose actuals are under 90% complete is skipped and retried on the next run (looks back 10 days). An Energy-Charts failure for one zone is printed and retried next run; the step is `continue-on-error` so it never blocks the India scores.

## Data freshness
Daily; a delivery day is scorable about 2 hours after it ends. Energy-Charts actuals settle within a day or two, and a day is re-scored while inside the 10-day look-back.

## Owner and status
Forecast thread. Active from 13 Dec 2026 (decision 0017); the first scores come on 15 Dec, the day after the first delivery day.
