# 0009: Live state factors were fitted on Open-Meteo history

Date: 10 Dec 2026. Status: accepted as temporary; refit planned.

## What happened
The per-state, per-model calibration factors in `features/live_state/calibration.json` were fitted in backtests whose day-ahead weather came from Open-Meteo's free API (previous-runs and historical-forecast archives). The demand coefficients in `features/demand/coefficients.json` are not affected: they were fitted on the IMD station weather inside the RE-FUSED panel (CC BY 4.0), as that file says. CLAUDE.md says Open-Meteo's free API is never in the live or paid product.

## Position
- No Open-Meteo request is made by any live or served code. The free state forecast carries 18 fitted numbers (3 states x 3 models x 2 technologies) derived from it. This is a grey area under Open-Meteo's non-commercial terms, acceptable only while the state forecast is free and labelled unscored.
- The paid plant API (`/v1/plant-forecast`, `features/plant_forecast`) does not use these factors: it is pure physics on ECMWF and NOAA grids.

## Plan
Refit before any paid tier uses state factors, and in any case at M4 when daily truth data flows: refit from our own stored live forecasts (ECMWF open data and NOAA GFS, archived by `live.yml` on the `live-data` branch) against Grid-India actuals, or from a paid Open-Meteo plan. Drop this decision once the refit lands.
