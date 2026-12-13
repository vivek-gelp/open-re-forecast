# 0017: European zone wind and solar forecast, trained on ECMWF's own past forecasts

Date: 12-13 Dec 2026. Status: built by the forecast thread under Vivek's standing "build out the entire thing"; reviewed before merge.

## Context
- power-paper-trade found that its edge in German and other European power depends on knowing tomorrow's wind and solar before the day-ahead gate (12:00 CET). The TSOs publish their D+1 forecasts about 18:00, after the gate.
- Vivek, 12 Dec: one owner per dataset, served by API and MCP (decision 0016). Wind and solar forecasts are this product's.
- GitHub ran our 08:40 UTC cron at 10:44 UTC on 12 Dec, and the paper-trading repo saw no scheduled runs at all that day.

## Decision
1. **Model.** For each zone, technology (wind onshore, wind offshore, solar) and weather model (ECMWF IFS, ECMWF AIFS, NOAA GFS), non-negative weights on 0.5 deg weather cells:
   - wind: a generic turbine curve on 100 m wind;
   - solar: clear-sky-shaped GHI.
   The weights are fitted as capacity factors against actuals. The models' capacity factors are averaged (the blend) and multiplied by the latest installed capacity. It is simple, fast and explainable, and needs no plant list.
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

7. **What is served.** A series whose walk-forward blend does not beat persistence is listed under `not_served` in the zone's model file and is not published. On the first training run that is Slovenia's solar, so Slovenia is left out. The choice uses the same walk-forward backtest that the response reports, so the served series' figures are slightly flattering (a selection effect); with one series dropped out of 32 the effect is small, and the live daily scores are the independent check. The past forecasts are served as issued with `run=` (last 90 runs).

## Backtest result (spike run 49065608669, 13 Dec 2026)
Data: 00Z runs from 1 Jan 2025 to 10 Dec 2026, 708 for IFS, 652 for AIFS and 709 for GFS. Scored from April 2025, after three training months, on about 14,700 delivery-day hours per zone. nMAE is the mean absolute error as % of installed capacity. The full table is in `report.md` on `spike-results` (`runs/49065608669/`).

| Zone | Wind onshore nMAE % (persistence, TSO) | Solar nMAE % (persistence, TSO) | Wind + solar skill vs persistence |
|---|---|---|---|
| DE | 2.94 (11.9, 1.77) | 1.19 (2.25, 0.72) | 70% |
| FR | 4.51 (16.3, 3.49) | 3.66 (4.18, 2.43) | 58% |
| NL | 5.62 (20.1, 5.73) | 3.67 (5.78, 3.87) | 65%, and 15% better than the TSO |
| BE | 5.33 (18.2, 4.34) | 3.41 (5.83, 2.10) | 64% |
| AT | 7.14 (23.8, 7.02) | 2.83 (4.70, 1.95) | 65% |
| CH | 8.49 (14.9, 8.73) | 2.89 (5.23, 6.52) | 45%, and 56% better than the TSO |
| CZ | 8.01 (16.4, n/a) | 3.25 (5.60, 1.62) | 43% |
| PL | 6.16 (18.5, 4.20) | 3.21 (5.02, 2.29) | 51% |
| HU | 6.73 (21.4, 6.88) | 3.74 (5.83, 2.73) | 38% |
| DK | 5.13 (22.2, 6.01) | 4.24 (6.40, 3.17) | 68%, and 13% better than the TSO |
| SI | n/a | 5.80 (4.88, 3.18): not served | n/a |

What it means:
- The blend beats persistence everywhere it is served, by 40-78% on wind. Persistence is the only other forecast a trader has at the noon gate without buying one.
- The blend beats each single model in most series, as decision 0008 found for India.
- The TSOs' forecasts are better in most zones, Germany above all (wind 1.8% vs 2.9%). But they are published about 18:00 D-1, after the gate, and they use later weather runs and plant data. We beat them on wind plus solar in NL, DK and CH, and match them on onshore wind in AT and HU.
- Our wind forecasts run low: by under 1.5% of capacity in the large zones, but 4-6% in AT, CH and CZ. The next model version should correct the bias and add more inputs (100 m wind direction, temperature for solar, the 06Z run for intraday).

## Follow-ups from review (13 Dec, m11 batch)
- Training for a test month now stops two runs before it, because a run's targets reach 47 h ahead.
- The capacity stand-in is the running maximum of actuals up to each hour, and a later capacity figure is never back-filled to earlier dates.
- Early issues made before all three models are in carry `partial_blend: true`.

## Not yet
- Bidding zones inside countries (DK1/DK2, IT-North, SE4, NO2), which need their own actuals.
- Probability bands.
- Bias correction and a richer model (see above).
