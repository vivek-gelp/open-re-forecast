# residual_load

## Purpose
Residual load (demand minus solar and wind), evening gap MWh and curtailment-risk hours per state.

## Inputs
Day-ahead solar, wind and demand forecasts.

## Outputs
Per-block residual load and daily bridge numbers.

## How to run and test
Planned.

## Depends on
features/day_ahead.

## How it fails
Demand forecast miss dominates residual error; both are shown separately on the page.

## Data freshness
n/a: planned, no code yet (residual load is computed in live_forecast for now).

## Owner and status
Planned, no code yet. Claude. Planned (M5).
