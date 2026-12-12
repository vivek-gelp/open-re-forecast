# energy_charts

## Purpose
Actual wind (onshore, offshore) and solar generation, installed capacity and the TSOs' day-ahead forecasts per European country, used to train and score the zone wind and solar forecast.

## Inputs
`https://api.energy-charts.info`: `/public_power` (15-min MW by production type), `/installed_power?time_step=monthly` (GW), `/public_power_forecast?forecast_type=day-ahead` (MW). Fetched quarter by quarter, 2 s apart.

## Outputs
`fetch_actuals` -> hourly MW DataFrame (columns `wind_onshore`, `wind_offshore`, `solar`, UTC hour starts); `fetch_installed` -> monthly MW; `fetch_tso_forecast` -> hourly MW. Raw JSON is kept untouched next to a `.meta.json` with URL and fetch time.

## How to run and test
`python -m pytest -q data/sources/energy_charts` (real samples in `samples/`, saved by the training job's first run). This cloud session cannot reach the host; it runs from GitHub Actions.

## Depends on
requests, pandas.

## How it fails
`FetchError` on a non-200 answer or after four rate-limit (429) waits; 404 means no data for that country and type, which leaves that series out. A zone whose actuals fail is skipped and listed in the training summary.

## Data freshness
Actuals within about an hour; installed capacity monthly, with a lag (the model uses last month's figure to avoid look-ahead). Data CC BY 4.0 (Fraunhofer ISE, from ENTSO-E and TSOs); we publish only our forecasts and error scores, never the raw series.

## Owner and status
Forecast thread, temporarily (decision 0017): European generation actuals belong to Carbon Sense (`grid-data/v1`), and this adapter is replaced by that API once it is hosted.
