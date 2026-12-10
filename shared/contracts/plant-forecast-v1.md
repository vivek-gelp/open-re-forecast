# plant-forecast/v1 (served to Plant Ledger)

Proposed by Plant Ledger (its `docs/contracts/forecast.md`, PR 4), accepted here 10 Dec 2026.

`GET {FORECAST_API_URL}/v1/plant-forecast?lat&lon&capacity_ac_kw&capacity_dc_kwp&tilt&azimuth&tracking=fixed|single_axis&start&end[&plant_ref]`
- Dates in IST, inclusive. Bearer token. `plant_ref` selects the calibrated (paid) tier once the customer's meter data is connected; without it the physics tier is returned.
- MCP tool `forecast_plant` returns the same JSON.

```json
{"contract": "plant-forecast/v1", "model_version": "...", "issue_time": "2026-12-11T09:00:00+05:30",
 "source": "ECMWF IFS open data; pvlib",
 "blocks": [{"start": "2026-12-12T00:00:00+05:30", "block": 1, "p10_mw": 0.0, "p50_mw": 0.0, "p90_mw": 0.0}]}
```
Guarantees the consumer checks: 96 blocks per day; p10 <= p50 <= p90 <= 1.05 x AC capacity; issue_time before the first block.
