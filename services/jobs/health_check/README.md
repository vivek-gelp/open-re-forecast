# health_check

## Purpose
Uptime and staleness check for the public site: fails when the forecast is older than 14 h, a state or every model is missing, or the weather API does not answer. Runs from the `health` workflow; a failed run emails the repo owner (GitHub's default notification).

## Inputs
`https://open-re-forecast.vercel.app/data/forecast/latest.json` and `/v1/weather/point`.

## Outputs
JSON `{ok, problems}` on stdout; exit code 1 when anything is wrong.

## How to run and test
`python -m services.jobs.health_check.check --base <url>`; `python -m pytest -q services/jobs/health_check`.

## Depends on
requests.

## How it fails
A network error from the runner raises and fails the run, which also alerts; check the `live` workflow first when the forecast is stale.

## Limits
Alerts only through GitHub's failed-run email to the owner. GitHub switches scheduled workflows off after 60 days without repository activity; re-enable `health` (and `live`) in the Actions tab if that happens.

## Data freshness
Every 6 h (GitHub cron, which can be late); alerts if scores are over 30 h old.

## Owner and status
Claude. Active (M9).
