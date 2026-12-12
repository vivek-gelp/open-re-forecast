# live_state

## Purpose
Live 15-min forecast of each state's solar and wind output in MW: one forecast per weather model, a weighted blend, and p10/p50/p90 bands. Daily summaries (energy, solar peak, evening wind).

## Inputs
15-min weather at cluster points per model (`layers/weather_points`), capacity (`layers/state_capacity`), `calibration.json` (scale factors and bands, with how they were fitted).

## Outputs
`model_blocks()`, `blend_models()` (columns `{solar,wind}_{p10,p50,p90}_mw`, per-model columns, `re_p50_mw`), `daily_summary()`.

## How to run and test
`python -m pytest features/live_state`.

## Depends on
layers/weather_points, layers/state_capacity, features/day_ahead (turbine curve).

## How it fails
A missing model drops out of the blend for the blocks it lacks (`*_models_n` shows how many contributed). Calibration is from Aug-Nov 2025 scaled by today's capacity until live truth data arrives (M4); the site says so.

## Data freshness
Twice a day with each `live` run; fixed factors fitted on Jan-Nov 2025 (to be refitted on the ECMWF archive).

## Owner and status
Claude. Active (M2). Model version `state-blend-0.1`.
