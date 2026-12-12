# 0016: Serve what we own live by API and MCP; extend weather beyond India

Date: 12 Dec 2026. Status: decided by Vivek.

## Context
Vivek, 12 Dec 2026: "Why do we need copies of the data? Can we not share the data through a API or MCP?", and then "Yes do that" when asked whether to bring the live API and MCP forward. Each dataset has one owner. The product that collects it stores it once and serves it. Others call it and never keep their own copy.

A new product, power-paper-trade, starts with Germany and needs weather and wind and solar forecasts. It will call this product rather than fetch its own.

## Decision
- This product owns and serves:
  - state forecasts (`/v1/forecast`);
  - public accuracy (`/v1/scores`);
  - blended weather (`/v1/weather/point`, `/v1/weather/grid`);
  - plant forecasts (`/v1/plant-forecast`, token).
- `/mcp` serves the same data as MCP tools. They call the REST handlers, so both always return the same numbers.
- Weather grids now cover regions: India (`in`) and Europe (`eu`, 34-72N, 12W-35E, Germany first). The ECMWF files are global, so Europe costs no extra download. GFS is fetched per region from NOMADS.
- A new region is one line in `data/sources/_grib.py` `REGIONS`, plus the same line in `apps/web/api/_common.py`. A test keeps the two equal.
- Forecasts stay batch jobs. The API and MCP only read what the jobs wrote.

## Not in this step
- German wind and solar generation forecasts: those need capacity, plant points and a truth source per country, as a later milestone.
- US and Australia regions.
- Rate limits and API keys for the open endpoints (M9).
