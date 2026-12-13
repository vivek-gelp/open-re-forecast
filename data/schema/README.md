# schema

## Purpose
Database tables and migrations for this product's own Supabase database.

## Inputs
Migration SQL files, numbered.

## Outputs
Tables: fetch_log, state_forecast (issue_time, valid_block, state_code, solar/wind/demand MW p10/p50/p90, model_version, source), accuracy_daily, plant_forecast_request (customer tables carry customer_id with row-level security).

## How to run and test
Planned: applied with the Supabase CLI in CI against a branch database.

## Depends on
Supabase Postgres + PostGIS.

## How it fails
Migration fails in CI before merge; never edited in place after merge.

## Data freshness
n/a: no database yet (decision 0001); this folder holds the planned table shapes only.

## Owner and status
Claude. Planned (M2).
