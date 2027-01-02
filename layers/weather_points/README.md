# weather_points

## Purpose
Turn each weather model's interval output at a point into 15-min series in IST: GHI shaped by the clear-sky curve, 100 m wind and 2 m temperature.

## Inputs
Per-point frames from `data/sources/ecmwf_open` and `data/sources/gfs` (valid_time UTC, interval_h, ghi_wm2, ws100, t2m_c).

## Outputs
`to_15min(df, lat, lon)` -> 15-min frame (ghi_wm2, ghi_clearsky_wm2, ws100, t2m_c), index = block start in Asia/Kolkata.

## How to run and test
`python -m pytest layers/weather_points`.

## Depends on
pandas, numpy, pvlib (BSD).

## How it fails
Intervals with near-zero clear-sky radiation (dawn, dusk) get k = 0 to avoid division blow-ups. Missing intervals leave NaN, which the forecast step reports as missing blocks.

## Data freshness
n/a: pure transforms of whatever weather series it is given.

## Owner and status
Claude. Active (M2).
