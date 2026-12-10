# ecmwf_open

## Purpose
Live weather for the product and for the globe: ECMWF IFS open data (0.25 deg) GHI, 2 m temperature, 100 m wind, cloud cover.

## Inputs
data.ecmwf.int open data, 00/12 UTC runs, steps 0-72 h.

## Outputs
Raw GRIB files with fetch log; per-point hourly series and the grid served by `weather/v1`.

## How to run and test
Planned.

## Depends on
ecmwf-opendata, xarray, cfgrib.

## How it fails
Run late or missing: job retries, then uses previous run and flags the forecast as stale.

## Data freshness
Twice daily. CC BY 4.0, credit ECMWF.

## Owner and status
Claude. Planned (M2).
