# zones

## Purpose
The European forecast zones: for each, a box of weather cells (including offshore wind areas), the Energy-Charts code of its actuals and its local time zone.

## Inputs
None (config in `zones.py`).

## Outputs
`ZONES`, `zone(code)`.

## How to run and test
Covered by `features/zone_wind_solar` and `services/jobs/zone_backtest` tests. Adding a zone is one line here, then a training run.

## Depends on
Nothing.

## How it fails
`zone()` raises KeyError listing the known zones. A box that misses part of a country under-forecasts it; the backtest shows it as bias.

## Data freshness
n/a: static config.

## Owner and status
Forecast thread. Active (decision 0017). Bidding zones inside countries (DK1/DK2, IT-North, SE4, NO2) need their own actuals first.
