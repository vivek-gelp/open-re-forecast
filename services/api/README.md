# services/api

## Purpose
The public and partner HTTP API. Stage 1 (now) is static JSON plus two small Python functions that Vercel runs next to the site:

| Route | Contract | Access |
|---|---|---|
| `/data/forecast/latest.json` | state-forecast/v1 | open, cached 5 min |
| `/v1/weather/point?lat&lon[&start&end]` | weather/v1 point (`shared/contracts/weather-v1.md`) | open, cached 5 min |
| `/v1/weather/grid?valid_time&bbox[&vars&model]` | weather/v1 grid | open, cached 5 min |
| `/v1/plant-forecast?lat&lon&capacity_ac_kw&capacity_dc_kwp&tilt&azimuth&tracking&start&end` | plant-forecast/v1 (`shared/contracts/plant-forecast-v1.md`) | `Authorization: Bearer <token>`; tokens in the `PLANT_API_TOKENS` environment setting (comma separated) |

The `/v1/...` paths are rewrites in `vercel.json` to functions in `apps/web/api/`; a test checks the rewrites match the contracts. The function code lives in `apps/web/api/` because Vercel serves functions from the deployed folder; this README is the service's description. FastAPI and the MCP server come at the trigger in `docs/scale.md`.

## Inputs
Weather grids `data/grids/<model>.npz` (written by `services/jobs/live_forecast`, copied into the `site` branch by `live.yml`); `layers/weather_grid`, `features/plant_forecast`.

## Outputs
JSON responses as above. Errors: 400 bad parameter, 401 bad token, 422 dates outside the forecast window, 501 calibrated tier (`plant_ref`) not enabled, 503 grids missing.

## How to run and test
`python -m pytest -q apps/web/test_api.py` (writes a tiny grid, checks auth, validation and a 96-block day).

## Depends on
layers/weather_grid, layers/weather_points, features/plant_forecast; Vercel Python runtime; `apps/web/requirements.txt`.

## How it fails
503 when the last live run wrote no grids (check the `live` workflow log); 422 when a client asks for a day the newest run does not fully cover (GFS/IFS reach about 78 h); 401 when `PLANT_API_TOKENS` is unset in Vercel.
500 FUNCTION_INVOCATION_FAILED with `No module named ...` in the Vercel runtime log means a function import broke on Vercel: each function adds its own folder to `sys.path` before importing `_common`, and `test_functions_import_like_vercel` checks this.

## Owner and status
Forecast thread. Stage 1 built on m8-apis; not yet deployed (Vercel project not created).

## Privacy and audit notes
- Plant coordinates arrive in the query string (the contract is GET) and so appear in Vercel request logs. Keep log retention at the platform default and never export logs; a POST variant comes with the paid tier.
- `issue_time` is the newest weather model run used; `published_at` is when our job wrote the grids. For day-ahead audits use `published_at`.
- Tokens are compared in constant time (`hmac.compare_digest`).
