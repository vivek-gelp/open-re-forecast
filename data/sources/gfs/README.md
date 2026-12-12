# gfs

## Purpose
NOAA GFS 0.25 deg forecasts for India, and grids for Europe (hourly to 78 h): surface downward shortwave, 100 m wind, 2 m temperature. One of the models in the blend.

## Inputs
NOMADS grib filter (`filter_gfs_0p25_1hr.pl`). India subregion 5-38N, 66-98E for points and the India grid. `fetch_region_grid()` fetches each other region in `REGIONS` (Europe, 33-73N, 13W-36E) for the grid only, from the same run. Each file is under `raw/gfs/<run>/<region>/` with its manifest.

## Outputs
`fetch_point_series(points, raw_dir)` -> ({(lat, lon): frame of valid_time UTC, interval_h, ghi_wm2, ws100, t2m_c}, run, label). Raw files per run under raw/gfs/<run>/ with manifest.json.

## How to run and test
`python -m pytest data/sources/gfs` (parses the real sample in `samples/`).

## Depends on
requests, cfgrib/eccodes, data/sources/_grib.py.

## How it fails
Run not yet complete: `latest_run()` steps back 6 h at a time, up to 24 h. NOMADS throttling: retried with backoff. DSWRF is a 6-hour running average; de-averaging is in `to_series`.

## Data freshness
4 runs a day (00, 06, 12, 18Z), available ~4 h after run time. US public domain.

## Owner and status
Claude. Active (M2).
