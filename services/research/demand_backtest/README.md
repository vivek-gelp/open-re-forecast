# demand_backtest

## Purpose
Backtest the daily demand model for RJ, GJ, TN on 2025 (train Jul 2019 - Dec 2024), with and without a recent-actual anchor, against same-weekday-last-week.

## Inputs
RE-FUSED panel (dem_energy_met_gwh, dem_max_demand_mw, IMD weather at load centres).

## Outputs
`scores.csv`, `coefficients.json` (used by the live demand forecast).

## How to run and test
`spike` workflow on an `m5-*` branch, or `python -m services.research.demand_backtest.run --out out`.

## Depends on
data/sources/re_fused, features/demand, features/accuracy.

## How it fails
Missing weather days are dropped from fitting and scoring. Column renames in RE-FUSED raise KeyError naming the column.

## Data freshness
n/a: one-off study (M5).

## Owner and status
Claude. Active (M5).
