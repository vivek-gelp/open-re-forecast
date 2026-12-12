# 0017: European zone wind and solar forecast, trained on ECMWF's own past forecasts

Date: 12-13 Dec 2026. Status: built by the forecast thread under Vivek's standing "build out the entire thing"; reviewed before merge.

## Context
- power-paper-trade found that its edge in German and other European power depends on knowing tomorrow's wind and solar before the day-ahead gate (12:00 CET). The TSOs publish their D+1 forecasts about 18:00, after the gate.
- Vivek, 12 Dec: one owner per dataset, served by API and MCP (decision 0016). Wind and solar forecasts are this product's.
- GitHub ran our 08:40 UTC cron at 10:44 UTC on 12 Dec, and the paper-trading repo saw no scheduled runs at all that day.

## Decision
1. **Model.** For each zone, technology (wind onshore, wind offshore, solar) and weather model (ECMWF IFS, ECMWF AIFS), non-negative weights on 0.5 deg weather cells:
   - wind: a generic turbine curve on 100 m wind;
   - solar: clear-sky-shaped GHI.
   The weights are fitted as capacity factors against actuals. The two models' capacity factors are averaged (the blend) and multiplied by the latest installed capacity. It is simple, fast and explainable, and needs no plant list.
2. **Training data.** ECMWF's own past open-data runs from the AWS Open Data bucket (CC BY 4.0), steps 21-48 (IFS, 3-hourly) and 18-48 (AIFS, 6-hourly, on the bucket from about March 2025) of the 00Z run. These are the forecasts as they were issued, so the backtest has no hindsight weather. Only the needed fields are read, by byte range.
   - This replaces any thought of using Open-Meteo, which stays out of the live and paid product (decision 0002).
   - The same archive can refit India's fixed factors (decision 0009).
3. **Honest backtest.** Walk-forward by month, with installed capacity lagged a month. Results are scored on the next local day against:
   - persistence (same hour two days earlier, known at the issue time);
   - the TSOs' own day-ahead forecast.
4. **Actuals.** Energy-Charts (Fraunhofer ISE, CC BY 4.0) provides actuals, installed capacity and TSO forecasts, fetched by `data/sources/energy_charts`.
   - European generation actuals belong to Carbon Sense (`grid-data/v1`), which is not hosted yet. This adapter is a stopgap and is replaced by that API when it is live.
   - We publish only our forecasts and error scores, never the raw series.
5. **Timing.** The ECMWF 00Z run lands about 07:35 UTC.
   - The `live` workflow has GitHub crons at 07:47, 08:17, 08:40 and 09:17 UTC.
   - A guard step skips a run when the newest ECMWF run was already used, or is not yet published, so extra triggers cost no extra Vercel deploys.
   - A Vercel cron (08:00-08:59 UTC) dispatches the workflow once Vivek sets `CRON_SECRET` and `GH_DISPATCH_TOKEN` in Vercel.
6. **Serving.** `/v1/zone-forecast` (also `/v1/forecast?zone=`) and the MCP tool `get_zone_forecast`. The contract is `docs/contracts/zone-forecast-v1.md`.

## Backtest result
See the PR and `report.md` on `spike-results` for the run that produced the models in `features/zone_wind_solar/models/`.

## Not yet
- GFS for the zones: its archive is on a different bucket (NOAA), so it is not in the blend yet.
- Bidding zones inside countries (DK1/DK2, IT-North, SE4, NO2), which need their own actuals.
- Probability bands.
- Serving the honest past forecasts by API.
- Scoring the live zone forecasts daily.
