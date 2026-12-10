# api

## Purpose
Public API and MCP server. Serves state forecasts, nowcast, accuracy, `weather/v1` (to the globe) and `plant-forecast/v1` (to Plant Ledger).

## Inputs
Result files and (later) tables written by jobs. The API never computes state forecasts.

## Outputs
Day one: static JSON at `/data/forecast/latest.json` on the site (contract `state-forecast/v1`, CORS open, 5-minute cache). Later: REST + MCP per contracts in `shared/contracts/`.

## How to run and test
Static stage: covered by `apps/web` smoke tests and the `live` workflow. Service stage: planned (M8).

## Depends on
services/jobs/live_forecast.

## How it fails
Stale data: every response carries issue_time; the site shows it. A failed run leaves the previous file in place.

## Owner and status
Claude. Static stage live with M2; service planned (M8).
