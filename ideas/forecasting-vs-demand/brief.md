# Renewable forecasting against demand (India, state level)

Validation thread, 10 Dec 2026. Desk research only; no spike run, nothing sampled.
Full scorecard with links: https://claude.ai/artifact/Mkh3BJF5R4UTnkykQJXviv

## Scorecard

| Gate | Finding | Verdict |
|---|---|---|
| 1 Problem | Storage developers, traders and analysts cannot see a day ahead how much of each state's demand solar and wind will cover per 15-min block; Grid-India publishes state actuals only daily, state RE forecasts stay inside SLDC/REMCs. ~2.1 TWh curtailed FY25-26 (Ember) while evenings ran 2.5-4.2 GW short (Apr-May 2026). | Go |
| 2 User | Storage developers, IEX traders, analysts (Ember, IEEFA, CEEW, Prayas), journalists. Workaround: hand-scraped Grid-India PDFs (4+ public scraper projects). Vivek to name five. | Go, pending names |
| 3 Prior art | Plant-level forecasting crowded (Manikaran 95+ GW, OCF Quartz with DeepMind, Solcast, REConnect). India Energy Atlas has state demand forecasts + grid map + IEX price forecasts but no RE forecast and no residual load. Ember is monthly history. | Go for state level; plant level moves to plant-twin |
| 4 Data (desk) | Grid-India PSP (daily state, 15-min all-India), RE-FUSED panel (CC BY), CEA API, Open-Meteo (CC BY, paid for commercial), GEM (licence unstated). None sampled. | Open |
| 5 Feasibility | Not run. Spike: 90-day backtest of next-day state solar+wind energy for RJ, GJ, TN vs PSP actuals; stop if not 20% better than persistence. | Spike needed, 2 days |
| 6 Risk | Forecasts read as official; India Energy Atlas copies fast; format changes; unstated licences. | Mitigations in doc |
| 7 Smallest proof | 3 states, next 48 h, demand + RE forecast, residual load, evening gap MWh, curtailment-risk hours, public daily accuracy. 3-4 weeks. | Go as scope |

Purpose: show first, sell second (API for traders and storage developers).

## Wedge
Only public state-by-state 15-min forecast of RE vs demand with residual load turned into bridge numbers, scored in public daily against Grid-India actuals.

## Levels Vivek named
- Single plant: goes to plant-twin (shared forecast engine).
- Part of grid (state): this v1.
- Region / world: later, via source adapters, starting with countries that publish openly.

## Shares with other ideas
Weather layer + plant list (globe), state evening gap (site-selection), forecast engine (plant-twin).

## Added 10 Dec (Vivek asked about live weather and sudden cloud)
v1 gets a live nowcast layer: next 6 h per state from geostationary satellite cloud motion (EUMETSAT Indian Ocean, INSAT, Open-Meteo satellite radiation; OCF Cloudcasting as starting model), refreshed every 15 min, with ramp alerts. Matters because schedules can be revised with ~2 h notice and 90% of penalties fall in 10% of blocks. Same method works worldwide (geostationary satellites cover all inhabited latitudes); feeds plant-twin intraday revisions.
