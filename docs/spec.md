# Spec: open renewables forecast, version 1

Source of truth for scope. Scope changes edit this file first, in their own pull request.
Validation dossier: `docs/dossier/ideas/forecasting-vs-demand/`. Scorecard: https://claude.ai/artifact/Mkh3BJF5R4UTnkykQJXviv

## Why
Storage developers, traders, analysts and journalists cannot see ahead how much of each Indian state's demand solar and wind will cover. Grid-India publishes state actuals once a day; state RE forecasts stay inside SLDCs and REMCs. India curtailed ~2.1 TWh in FY25-26 while evenings ran 2.5-4.2 GW short. Nobody publishes a state RE forecast against demand, or scores one in public.

## Product in one line
A free, open, public view and API of solar and wind forecasts against demand, state by state, with a live 0-6 h satellite nowcast, ramp alerts and a public daily accuracy score. People pay only for more accuracy: plant-level forecasts calibrated on their own meter data, finer updates, an API with an uptime guarantee.

## In (version 1)
- India, three states: Rajasthan, Gujarat, Tamil Nadu.
- Day-ahead and D+2 forecasts per 15-min block: solar MW, wind MW, demand MW, residual load (demand minus solar and wind), evening gap MWh, curtailment-risk hours.
- Nowcast 0-6 h per state from geostationary satellite cloud motion, refreshed every 15 min, with ramp alerts (on the page and by email or Telegram).
- Public daily accuracy page: our forecast against Grid-India actuals and against persistence, every day, never hidden.
- Public API and MCP server (free, rate limited): state forecasts, nowcast, accuracy, and the weather feed the globe product reads.
- Plant forecast endpoint `plant-forecast/v1` (contract agreed with Plant Ledger): weather-and-physics forecast for any plant; calibrated tier switched off until a customer's meter data arrives.
- Every number shows its source, method and as-of time. Derived data CC BY 4.0; code under a permissive licence.

## Out (version 1), by name
Other states and countries; calibration on customer meter data; billing and paid plans; user accounts beyond API keys; 5-min updates; price forecasts; mobile app; NIWE ground data (access requested only); plant-level 3D or plant operations views (Plant Ledger product); globe display (renewables-globe product).

## Honest limits
Grid-India publishes state RE actuals as daily energy only, so state accuracy is scored on daily energy; the 15-min shape is scored against all-India 15-min data. Open-Meteo's free API is non-commercial and is used only for research backtests; the live product uses ECMWF open data (CC BY 4.0).

## Success measure (counted 4 weeks after launch)
1. Day-ahead daily solar+wind energy error (NMAE) at least 20% lower than persistence in each of the 3 states, from the public accuracy page.
2. Nowcast replay: ramp alerts give at least 60 min warning on at least half of large ramps (over 15% of state capacity within an hour).
3. Five named users open it weekly; two use the API or MCP.

## Stop condition
- Milestone 1 spike under 20% skill vs persistence on realistic timing: change inputs or model once, then stop or re-scope.
- Fewer than two of the five named users still using it 4 weeks after launch: change course.

## Date
Build start 10 Dec 2026. Launch target 15 Jan 2027 (about 4 working weeks, allowing for holidays). Measure on 12 Feb 2027.
