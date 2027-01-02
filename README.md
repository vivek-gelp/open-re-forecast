# web

## Purpose
Public website: per-state forecast (cards, 15-min chart with p10-p90 band and per-model lines, daily totals), accuracy page, method and sources.

## Inputs
`data/forecast/latest.json` (contract `state-forecast/v1`), copied in at deploy time by the `live` workflow.

## Outputs
Static site (HTML, CSS, JS; Chart.js from jsDelivr). Deployed on Vercel from the `site` branch, which the `live` workflow rebuilds as main's `apps/web` plus the newest data.

## How to run and test
`python -m services.jobs.live_forecast.run --out apps/web/data` then `python -m http.server -d apps/web`. Smoke test: `python -m pytest apps/web`.

## Depends on
services/jobs/live_forecast output.

## How it fails
No data file: the page shows "Forecast data is not available right now". A model missing from a run is named under the chart.

## Data freshness
Rebuilt by every `live` run; each page shows the issue time and source of its numbers.

## Owner and status
Claude. Active (M2). Static by design for v1 (decision 0007); Next.js only if interactivity needs it.
