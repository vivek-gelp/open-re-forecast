# zone_backtest

## Purpose
Train the European zone wind and solar models and measure them honestly: a walk-forward backtest on past ECMWF 00Z forecasts as issued, against Energy-Charts actuals, persistence and the TSOs' own day-ahead forecasts.

## Inputs
`data/sources/ecmwf_archive` and `data/sources/gfs_archive` (cached under `archive/<model>/`), `data/sources/energy_charts` (raw cached under `archive/raw/`), `layers/zones`.

## Outputs
`out/summary.json`, `out/report.md`, `out/models/<zone>.json` (fitted on all months; a series that does not beat persistence in the walk-forward is listed under `not_served` and left out), `out/backtest/<zone>_<tech>.parquet` (hourly honest past forecasts with actual, persistence and TSO), `out/samples/` (small raw files for parser tests). Published to the `spike-results` branch by the `spike` workflow.

## How to run and test
On GitHub Actions: dispatch the `spike` workflow with `job=services.jobs.zone_backtest.run` (the archive is cached between runs). Locally: `python -m services.jobs.zone_backtest.run --out out --start 2026-11-01 --zones DE` (needs Energy-Charts, which this cloud session cannot reach). Tests: `python -m pytest -q services/jobs/zone_backtest`.

## Depends on
data/sources/ecmwf_archive, data/sources/energy_charts, layers/zones, features/zone_wind_solar.

## How it fails
A day missing on the bucket is skipped and listed (`archive_missing`), and a `<day>.missing` marker stops later runs asking again. S3 throttles heavy reads (503 SlowDown), so a full archive takes several runs: `--budget-min` (spike.yml sets 60) caps the minutes each model spends fetching new days, the archive is cached between runs, and each run trains on what it has (`days_used` in `summary.json`). A zone whose actuals cannot be fetched is listed with its error; the others go on. Each month is forecast only by a model fitted on earlier months with last month's installed capacity, so there is no look-ahead; the first three months are training only.

## Data freshness
Run by hand (monthly refit is the aim). Training window in `summary.json`.

## Owner and status
Forecast thread. Active (decision 0017).
