# weather_grid

## Purpose
One compact grid file per weather model per region per run (India and Europe, `data/sources` `REGIONS`) (GHI, 100 m wind, 2 m temperature), so plant forecasts and the globe's `weather/v1` can read weather anywhere in a covered region without re-downloading GRIB.

## Inputs
Per-step datasets cropped by `data/sources/_grib.crop` inside the ECMWF and GFS fetchers (ECMWF 0.25 deg; GFS thinned to 0.5 deg).

## Outputs
`build_grid()` writes `<model>.npz` (lat, lon, valid_time, interval_h, ghi_wm2, ws100, t2m_c as float16). `load_grid()`, `sample_series(g, lat, lon)` (nearest cell, same columns as point series).

## How to run and test
`python -m pytest layers/weather_grid` (uses the real IFS sample).

## Depends on
data/sources/_grib, numpy, pandas.

## How it fails
float16 rounds GHI to about 0.5 W/m2 at 1000 W/m2, which is below model error. Points outside a region return the nearest edge cell; the API picks the region first and rejects points outside every region.

## Data freshness
Rebuilt by every `live` run (after the ECMWF 00Z and 12Z runs, plus GFS); each file carries `run` and `published`.

## Owner and status
Claude. Active (M8).
