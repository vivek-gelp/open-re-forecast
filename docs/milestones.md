# Milestones

Each milestone is a vertical slice from data source to screen, 1 to 3 days, ending deployed and shown working. Riskiest first. Each has a goal line that can be handed to an agent as its goal for an unattended run: the agent keeps working until the "done when" holds or it hits a stop, then reports.

| # | Slice | Days | Done when (goal line) | Shown by |
|---|---|---|---|---|
| M1 | Backtest spike: RJ, GJ, TN daily solar+wind energy, day-ahead vs persistence, 90 days monsoon + Jan-Mar dry season | 2 | `spike-results` holds scores for 3 states x 2 windows with realistic timing, and docs/decisions records go/change/stop against the 20% rule | Scores table + static accuracy page preview |
| M2 | Live day-ahead for Rajasthan: ECMWF open data job -> forecast table -> `/v1/state-forecast` -> web chart | 3 | Deployed preview shows tomorrow's 96 blocks for RJ, refreshed by a scheduled job, with source and as-of | Preview link |
| M3 | Nowcast replay spike: satellite cloud motion on 5 cloudy days in RJ/GJ, lead time measured | 3 | Report of ramp warning lead times vs actual all-India 15-min solar, with go/stop on the 60 min target | Replay chart |
| M4 | Grid-India daily ingest (test reachability from Actions first, see decision 0005) + public daily accuracy for RJ | 2 | Accuracy page updates itself each morning; ingest stops loudly on row-count or total mismatch | Preview link |
| M5 | Demand forecast, residual load, evening gap, curtailment-risk hours for RJ | 3 | RJ page shows all five numbers with method notes | Preview link |
| M6 | GJ and TN through the same adapters | 2 | Adding a state was config + points only, no code change in features | Preview link |
| M7 | Live nowcast + ramp alerts, 3 states | 3 | Nowcast layer refreshes every 15 min; a test alert reaches email/Telegram | Preview + alert screenshot |
| M8 | APIs for the other products + MCP: `plant-forecast/v1` (Plant Ledger), `weather/v1` (globe) | 2 | Plant Ledger's client checks pass against our preview URL; globe reads weather from it | Contract tests green |
| M10 | European zone wind and solar (decision 0017): DE first, 11 zones by config, from ECMWF 00Z before the 12:00 CET gate | 2 | `/v1/zone-forecast` on production shows tomorrow's hourly MW per zone by 09:00 UTC, with a walk-forward backtest vs persistence and TSO in the PR | Production link + report |
| M9 | Launch hardening: licences, as-of dates, error tracking, analytics, uptime check, report-wrong-data, budget alert | 1 | Release checklist in docs/release.md all ticked | Production link |

Weather sources, nowcast inputs and scoring follow docs/decisions/0005.

Current (10 Dec 2026): M1, M2, M3 (replay, decision 0010), M5 (daily demand), M6 (three states share the same adapters), M8 (APIs) merged; production site live. Open: M4 truth feed (route to Grid-India data), M7 live nowcast (licensed satellite + cloud motion), M9 checklist in docs/release.md.
