# gfs_archive

## Purpose
Past NOAA GFS forecast runs, as a third weather model for training and backtesting the European zone wind and solar models (next to ECMWF IFS and AIFS from `data/sources/ecmwf_archive`).

## Inputs
`https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.<YYYYMMDD>/00/atmos/gfs.t00z.pgrb2.0p25.f<step>{,.idx}`: the AWS Open Data copy of NOAA's GFS. Only the byte ranges of DSWRF (surface), UGRD and VGRD (100 m) at steps 21-48 are read.

## Outputs
`fetch_day(day)` -> `{steps, lat, lon, ws100[step, lat, lon], ghi_wm2[step, lat, lon]}`: the same shape and meaning as `ecmwf_archive.fetch_day` (0.5 deg over lat 41-61, lon -5 to 25; GHI the mean over the 3 h ending at the step, de-averaged from GFS's 6-hourly running means).

## How to run and test
`python -m pytest -q data/sources/gfs_archive` (real .idx excerpt in `samples/`). A live fetch takes about 20 s a day from a cloud session.

## Depends on
requests, cfgrib/eccodes through `data/sources/_grib.py`.

## How it fails
`MissingRun` when a file or field is missing (skipped and listed by the training job). Network errors and S3 throttling (503 SlowDown) are retried six times with backoff from 5 s.

## Data freshness
The 00Z run appears about 03:30-04:00 UTC; the archive goes back years. US public domain (NOAA).

## Owner and status
Forecast thread. Active from 13 Dec 2026 (decision 0017).
