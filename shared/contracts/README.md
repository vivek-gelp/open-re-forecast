# contracts

## Purpose
Contracts for data crossing product boundaries (APIs, not code).

## Inputs
Agreements with Plant Ledger and renewables-globe.

## Outputs
`plant-forecast-v1.md`, `weather-v1.md`, `plants-from-globe.md`. State forecasts (`/v1/forecast`), scores (`/v1/scores`) and the MCP tools are described in `services/api/README.md`.

## How to run and test
Contract tests live in services/api once built.

## Depends on
None.

## How it fails
A contract change without a version bump breaks a consumer; bump the version instead.

## Owner and status
Claude. Active.
