# nowcast

## Purpose
0-6 h solar nowcast per state from satellite cloudiness, for sudden cloud and ramp warnings. v0 = persistence of the satellite clear-sky index blended into NWP as lead time grows; v1 adds cloud motion.

## Inputs
Satellite GHI at cluster points (Open-Meteo satellite radiation for research replay; Himawari/INSAT direct for live), clear-sky GHI (pvlib), NWP forecast.

## Outputs
`clear_sky_index`, `persistence_nowcast`, `blend_weight`, `ramp_events`.

## How to run and test
`python -m pytest features/nowcast`; replay: `services/research/nowcast_replay`.

## Depends on
pandas, numpy; layers/weather_points for clear-sky.

## How it fails
At dawn and dusk the clear-sky index is undefined (clear-sky < 50 W/m2) and is left empty; the nowcast falls back to NWP there.

## Data freshness
n/a until a licensed live satellite feed exists (decision 0010).

## Owner and status
Claude. Active (M3).
