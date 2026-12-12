# plant_forecast

## Purpose
Plant-level solar forecast for the `plant-forecast/v1` contract (served to Plant Ledger and API users). Physics tier now; calibrated tier (per-plant correction on the customer's meter data) later, behind `plant_ref`.

## Inputs
Weather grids per model (`layers/weather_grid`), plant lat/lon, AC kW, DC kWp, tilt, azimuth, tracking (`fixed` or `single_axis`), start/end dates (IST).

## Outputs
Dict matching `docs/contracts/plant-forecast-v1.md`: contract, model_version, issue_time, source, tier, blocks (start, block 1-96, p10/p50/p90 MW).

## How to run and test
`python -m pytest features/plant_forecast`.

## Depends on
layers/weather_grid, layers/weather_points, pvlib (BSD), numpy, pandas.

## How it fails
Grids older than the requested dates give fewer than 96 blocks per day; the API refuses such requests. Erbs decomposition is approximate at low sun.

## Data freshness
Per request, from the newest weather grid (issue time in every response).

## Owner and status
Claude. Active (M8). Model `plant-physics-0.1`.
