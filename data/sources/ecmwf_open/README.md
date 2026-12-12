# ecmwf_open

## Purpose
Live weather for the product and for the globe: ECMWF open data, IFS (3-hourly) and AIFS single (6-hourly), 0.25 deg: surface solar radiation (ssrd), 100 m wind, 2 m temperature. Two of the models in the blend.

## Inputs
data.ecmwf.int open data, 00/12 UTC runs, steps 0-72 h.

## Outputs
`fetch_point_series(key, points, raw_dir)` -> ({(lat, lon): frame of valid_time UTC, interval_h, ghi_wm2, ws100, t2m_c}, run, label). Raw GRIB per run under raw/ecmwf_open/<model>/<run>/ with manifest.json. With a `grid` dict it also collects each step cropped to every region in `REGIONS` (India, Europe) for the `weather/v1` grids. The files are global, so a new region costs no extra download.

## How to run and test
`python -m pytest data/sources/ecmwf_open` (parses the real sample in `samples/`).

## Depends on
ecmwf-opendata, xarray, cfgrib.

## How it fails
Run late or missing: job retries, then uses previous run and flags the forecast as stale.

## Data freshness
Twice daily. CC BY 4.0, credit ECMWF.

## Owner and status
Claude. Active (M2).
