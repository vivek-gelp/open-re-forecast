# zone_wind_solar

## Purpose
Hourly wind (onshore, offshore) and solar generation forecast, in MW, for European zones for the next local day, made from the ECMWF 00Z run before the 11:00 UTC day-ahead gate (decision 0017).

## Inputs
- Training (`model.py`): 3-hourly 100 m wind and interval-mean GHI on 0.5 deg cells (past runs from `data/sources/ecmwf_archive` and `data/sources/gfs_archive`); capacity factors from Energy-Charts actuals over installed capacity.
- Live (`live.py`): the Europe IFS, AIFS and GFS grids the `live` job writes (`data/grids/eu/{ifs,aifs,gfs}.npz`; hourly GFS GHI is averaged to the 3 h means it was trained on) and the trained models in `models/<zone>.json` (weights per weather model and technology). The models' capacity factors are averaged.

## Outputs
`forecast_all(grid, issued)` -> the zone-forecast/v1 document (`docs/contracts/zone-forecast-v1.md`): per zone hourly MW per technology plus wind total and wind+solar total, delivery day, installed capacity and the model's backtest error.

## How to run and test
`python -m pytest -q features/zone_wind_solar`. Training: `services/jobs/zone_backtest`; its `out/models/*.json` and `out/hindcast/*.json` (walk-forward forecasts served by `/v1/zone-forecast/history`) are reviewed and copied into `models/` and `hindcast/`.

## Depends on
numpy, pandas, scipy (non-negative least squares).

## How it fails
`NotA00ZRun` for a 12Z grid (the models are trained on 00Z; the live job then keeps the previous forecast). A zone whose model fails is listed under `zones_failed`. Fast capacity growth between model refits shows up as under-forecast; `installed_mw.as_of` says which capacity was used.

## Data freshness
Forecast daily from the 00Z run (about 08:00 UTC). Models are refitted by hand from the training job (monthly is the aim); `trained.to` in each zone says when.

## Owner and status
Forecast thread. Active from 13 Dec 2026, version zone-ws-1.0.
