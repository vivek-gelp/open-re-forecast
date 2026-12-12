# demand

## Purpose
Daily state demand forecast (energy met GWh and peak MW) for residual load and the evening gap.

## Inputs
Calendar, daily max temperature, cooling degrees, rain at load centres; optionally the latest known actual (anchor).

## Outputs
`design_matrix`, `fit`, `predict` (log-linear least squares with a small ridge).

## How to run and test
`python -m pytest features/demand`; backtest: `services/research/demand_backtest`.

## Depends on
pandas, numpy.

## How it fails
Without anchors the trend term carries the level, so a structural jump (new large load) shows as bias until actuals arrive; the accuracy page reports bias separately.

## Data freshness
Model fitted on 2019-2024 Grid-India data (RE-FUSED); not refitted since. Temperatures come from each live run.

## Owner and status
Claude. Active (M5).
