# api

## Purpose
Public REST API and MCP server. Serves state forecasts, nowcast, accuracy, `weather/v1` (to the globe) and `plant-forecast/v1` (to Plant Ledger).

## Inputs
Result tables written by jobs. The API never computes forecasts.

## Outputs
JSON per contracts in `shared/contracts/`; MCP tools with the same shapes.

## How to run and test
Planned: FastAPI, contract tests from the consumer repos' expectations.

## Depends on
data/schema.

## How it fails
Stale results: every response carries issue_time and as_of; health endpoint reports source ages.

## Owner and status
Claude. Planned (M2, M8).
