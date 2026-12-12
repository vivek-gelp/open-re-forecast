# blend

## Purpose
Combine forecasts from several weather models (ECMWF IFS, ECMWF AIFS, DWD ICON, NOAA GFS) into one, giving more weight to the models that have been more accurate recently for that state and technology.

## Inputs
Actual series and a frame of per-model forecasts on the same index (each already calibrated by `features/day_ahead`).

## Outputs
`inverse_error_blend(actual, forecasts, window, lag_days)` -> (blended series, weights frame). `equal_blend(forecasts)`.

## How to run and test
`python -m pytest features/blend`.

## Depends on
pandas, numpy.

## How it fails
Too little history: falls back to equal weights. A model missing on a day is dropped for that day. Weights are logged per day so a sudden swing can be traced to one model.

## Data freshness
n/a: combines the model series of the run it is given.

## Owner and status
Claude. Active (M2).
