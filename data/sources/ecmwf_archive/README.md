# ecmwf_archive

## Purpose
Past ECMWF open-data forecast runs (IFS, optionally AIFS), for training and backtesting the European zone wind and solar models on forecasts as they were actually issued.

## Inputs
`https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/<YYYYMMDD>/00z/ifs/0p25/oper/<YYYYMMDD>000000-<step>h-oper-fc.{index,grib2}`: the AWS Open Data copy of data.ecmwf.int, kept after the live window. Only the byte ranges for `100u`, `100v` and `ssrd` at steps 21-48 are read (about 4 MB a step instead of 120 MB).

## Outputs
`fetch_day(day)` -> `{steps, lat, lon, ws100[step, lat, lon], ghi_wm2[step, lat, lon]}` cropped to `ARCHIVE_BOX` (lat 41-61, lon -5 to 25) at 0.5 deg. GHI is the mean over the interval ending at each step, the same quantity as the live grids (`layers/weather_grid`). The training job caches one npz per day.

## How to run and test
`python -m pytest -q data/sources/ecmwf_archive` (parses the real IFS sample in `data/sources/ecmwf_open/samples`). A live fetch: `python -c "from data.sources import ecmwf_archive as a; print(a.fetch_day('2025-12-01')['ws100'].shape)"` (about 45 s from a cloud session).

## Depends on
requests, cfgrib/eccodes through `data/sources/_grib.py`.

## How it fails
`MissingRun` when the bucket lacks a day or a field (logged and skipped by the training job; the count is in its summary). Network errors and S3 throttling (503 SlowDown) are retried six times with backoff from 5 s. A changed index format would raise `MissingRun` listing the params found.

## Data freshness
Runs appear on the bucket about 07:35 UTC (00Z). The archive reaches back to at least January 2025 at 0.25 deg. Licence CC BY 4.0, Copyright ECMWF (attribution in every output).

## Owner and status
Forecast thread. Active since 12 Dec 2026 (decision 0017).
