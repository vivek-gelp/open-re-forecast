# day_ahead

## Purpose
Day-ahead state solar and wind forecast.

## Inputs
Daily weather proxies from `layers/state_points` + `data/sources/*`; actuals up to the issue time.

## Outputs
`solar_proxy`, `wind_power_proxy`, `rolling_calibrated_forecast` (v0). Later: 15-min blocks with p10/p50/p90.

## How to run and test
`python -m pytest features/day_ahead`.

## Depends on
pandas, numpy.

## How it fails
Calibration needs at least 7 past days with actuals; earlier days return NaN by design (no look-ahead).

## Data freshness
n/a: research code for the M1 backtest; uses the data its caller fetched.

## Owner and status
Claude. Active (M1).
