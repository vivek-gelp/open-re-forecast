# 0008: Multi-model blend and demand results

Date: 10 Dec 2026. Claude. Vivek asked (10 Dec) to build the whole product and blend multiple models for accuracy.

Blend backtest (run 48571126679, held-out windows, realistic timing, daily solar+wind energy, skill vs persistence):

| State | Jan-Mar 2025 | May-Jul 2025 |
|---|---|---|
| Rajasthan | 0.39 (IFS alone 0.38) | 0.40 (0.36) |
| Gujarat | 0.71 (0.71) | 0.54 (0.47) |
| Tamil Nadu | 0.61 (0.60) | 0.16 (0.12) |

- Models with archive data: ECMWF IFS, DWD ICON, NOAA GFS. AIFS has no previous-runs archive on Open-Meteo, so it is in the live blend but unscored.
- The error-weighted blend and the equal blend scored within 0.02 of each other; live uses equal weights until live actuals allow per-day weighting (features/blend is ready).
- Per-model calibration factors (Jan-Nov 2025) differ a lot for wind (GFS ~1, IFS ~3-4 in RJ/GJ): ECMWF's 100 m wind runs low against turbine output. Now applied per model in the live forecast (model state-blend-0.2).
- Tamil Nadu monsoon is still under the 20% rule (0.16). Next levers: capacity-weighted wind points (plants API from the globe) and hub-height wind.
- ICON is not in the live feed yet: DWD publishes it on an icosahedral grid that needs regridding.

Demand (run 48575574252, train Jul 2019-Dec 2024, test 2025): unanchored NMAE energy RJ 8.5% (bias +6.7%), GJ 5.5%, TN 4.1%; anchored on d-2 actuals 3.0-3.8%, 53-58% better than same-weekday-last-week. Live uses the unanchored model until actuals are ingested (decision card to Vivek on the fetch route). 15-min demand shape needs a state load-profile source; until then residual load is shown as daily energy and an evening gap (peak demand minus 6-10 pm wind).
