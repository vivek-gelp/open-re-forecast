# apps/web/api (the HTTP API and MCP server)

## Purpose
The public and partner HTTP API and MCP server (decision 0016). These are small Python functions that Vercel runs next to the site. They only read what the batch jobs wrote:

| Route | Contract | Access |
|---|---|---|
| `/data/forecast/latest.json` | state-forecast/v1 | open, cached 5 min |
| `/v1/weather/point?lat&lon[&start&end]` | weather/v1 point (`docs/contracts/weather-v1.md`) | open, cached 5 min |
| `/v1/weather/grid?valid_time&bbox[&vars&model]` | weather/v1 grid | open, cached 5 min |
| `/v1/forecast[?state=IN-RJ][&date][&blocks=1]` | state-forecast/v1 (daily totals; 15-min blocks on request) | open, cached 5 min |
| `/v1/zone-forecast[?zone=DE][&all_hours=1][&run=YYYY-MM-DD]`, `?runs=1` (also `/v1/forecast?zone=`) | zone-forecast/v1 (`docs/contracts/zone-forecast-v1.md`): hourly wind and solar MW per European zone for the next local day; `run=` a past forecast as issued (last 90 runs) | open, cached 5 min |
| `/v1/zone-forecast/history?zone=DE[&from][&to]` | zone-forecast/v1 history: hourly hindcast (walk-forward, from Apr 2025) and issued forecasts for one zone, up to 400 days per call | open, cached 15 min |
| `/v1/scores[?state]` | scores/v1 public view (derived numbers only) | open, cached 5 min |
| `/mcp` | MCP, Streamable HTTP, stateless, JSON responses. Tools: `get_state_forecast`, `get_zone_forecast`, `get_accuracy`, `get_weather_point`, `get_weather_grid`, each calling the REST handler above | open |
| `/v1/plant-forecast?lat&lon&capacity_ac_kw&capacity_dc_kwp&tilt&azimuth&tracking&start&end` | plant-forecast/v1 (`docs/contracts/plant-forecast-v1.md`) | `Authorization: Bearer <token>`; tokens in the `PLANT_API_TOKENS` environment setting (comma separated) |

The `/v1/...` paths and `/mcp` are rewrites in `vercel.json` to the functions in this folder (Vercel serves functions from the deployed folder, so the code lives next to the site). A test checks that the rewrites match the contracts.

`/api/cron-dispatch` is called by Vercel Cron (schedules in `vercel.json`, 08:00 and 20:00 UTC; on the free plan it fires within that hour) and starts the `live` workflow, because GitHub's own crons fire late or not at all. It needs `CRON_SECRET` and `GH_DISPATCH_TOKEN` (fine-grained, this repo only, Actions read and write) in the Vercel project settings; without them it answers 503 and the GitHub crons remain the only trigger.

Weather covers the regions in `_common.REGIONS`: India and Europe. A point outside them gets 400 with the coverage. Plant forecasts are India only.

MCP clients connect to `https://open-re-forecast.vercel.app/mcp`. It was tested with the official MCP Python SDK 2.3 client (initialize, tools/list, tools/call). Limits: 64 KB per request (413 above), 20 messages per batch; params that are not an object get -32602; a failing tool returns a fixed message and the detail goes to the function log only. Per-client rate limits come with M9.

## Inputs
Weather grids `data/grids/<region>/<model>.npz`, `data/forecast/latest.json`, `data/forecast/zones.json` and `data/scores/latest.json` (written by `services/jobs/live_forecast`, copied into the `site` branch by `live.yml`); `layers/weather_grid`, `features/plant_forecast`.

## Outputs
JSON responses as above. Errors: 400 bad parameter, 401 bad token, 422 dates outside the forecast window, 501 calibrated tier (`plant_ref`) not enabled, 503 grids missing.

## How to run and test
`python -m pytest -q apps/web/test_api.py`. It writes tiny India and Europe grids plus a forecast and scores file, then checks auth, validation, a 96-block day, region routing, forecast and score filters, and MCP initialize, tools/list and tools/call.

## Depends on
layers/weather_grid, layers/weather_points, features/plant_forecast; Vercel Python runtime; `apps/web/requirements.txt`.

## How it fails
503 when the last live run wrote no grids for that region (check the `live` workflow log for `grid FAILED` or `gfs eu fetch FAILED`), or when no forecast or scores file is published yet; 422 when a client asks for a day the newest run does not fully cover (GFS/IFS reach about 78 h); 401 when `PLANT_API_TOKENS` is unset in Vercel.
500 FUNCTION_INVOCATION_FAILED with `No module named ...` in the Vercel runtime log means a function import broke on Vercel: each function adds its own folder to `sys.path` before importing `_common`, and `test_functions_import_like_vercel` checks this.

## Data freshness
Serves what the last `live` run published: weather and India forecasts twice a day (after the ECMWF 00Z and 12Z runs), European zone forecasts once a day (00Z run, about 08:00 UTC), scores once a day. Every response carries its issue or run time.

## Owner and status
Forecast thread. Live on production since 10 Dec; forecast, scores, MCP and Europe weather added 12 Dec (decision 0016); zone forecast and cron dispatch added 12-13 Dec (decision 0017).

## Privacy and audit notes
- Plant coordinates arrive in the query string (the contract is GET) and so appear in Vercel request logs. Keep log retention at the platform default and never export logs; a POST variant comes with the paid tier.
- `issue_time` is the newest weather model run used; `published_at` is when our job wrote the grids. For day-ahead audits use `published_at`.
- Tokens are compared in constant time (`hmac.compare_digest`).
