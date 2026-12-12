# truth_ingest

## Purpose
The daily truth and scoring job. Each morning it fetches the CEA Daily Renewable Generation Report for the last 10 days. This is the backup truth (decision 0011); Grid-India PSP replaces it once that feed runs. The job keeps each report raw, adds its state rows to a clean table, and scores every kept forecast against that table, day-ahead and D+2, with D-2 persistence as the baseline. The accuracy page shows the result.

## Inputs
A checkout of the `live-data` branch (`--data`):
- `forecast/history/*.json`, the forecasts written by the live job
- `forecast/EXCLUDE_FROM_SCORING.md`, which lists forecasts from branch runs to skip

It also reads the CEA reports through `data/sources/cea_re`.

## Outputs
These are written on `live-data`:
- `truth/raw/cea_re/YYYY/MM/Report-<date>.xlsx` plus its `.json` manifest, untouched
- `truth/clean/cea_re.csv`: one row per state, day and basis, carrying `country_code`, `source_id`, `as_of`, the source URL and the fetch time
- `scores/latest.json` (contract `scores/v1`, private): `published`, `basis`, truth attribution and `last_day`, plus the per-day pairs and a per-state summary (NMAE, persistence NMAE, skill) under each basis
- `scores/public.json`: what the site may show. Until a basis is published it holds no forecast or actual numbers, only the matched day count, the truth name and the last day. Once published it holds only the per-state summary (error ratios, day counts). CEA's printed daily figures never go to the site; their terms allow derived numbers with attribution only.

The `live` workflow copies only `scores/public.json` into the site, as `data/scores/latest.json`.

## How to run and test
`python -m pytest -q services/jobs/truth_ingest`. Runs from the `truth` workflow on main only, daily at 06:30 UTC and again at 12:30 UTC (GitHub drops or delays crons, and CEA is sometimes late; a re-run replaces the day it re-fetches). To run it by hand: `python -m services.jobs.truth_ingest.run --data <live-data checkout>`.

## Depends on
data/sources/cea_re, features/accuracy, pandas.

## How it fails
- Scores are published on CEA's geographic basis (`PUBLISH_BASIS`). It matches the calibration truth, RE-FUSED, exactly (decision 0013). Setting it back to `None` unpublishes them: `public.json` then holds no numbers and the page says scores are being collected.
- These stop the run, and nothing is committed:
  - a structure failure: an unknown state name, the wrong date in the file, a missing column, or 3 or more reports in the window (or all of them) failing their own totals
  - a value out of range (negative, or more than 2000 MU for one state-day)
- A report in the flat layout without totals (`LayoutError`), or one whose own totals don't add up (`TotalsError`), is kept raw, listed in `truth.unverified_days` with the reason, and not scored. It doesn't stop the run (decision 0014).
- A report that isn't published yet is listed in `truth.missing_recent_days` and retried on the next run, since each run checks 10 days.
- Re-running is safe: a re-fetched day replaces the stored rows for that day and source, never adds to them. Two-row territories (IN-DH) are summed within one parse only.
- Raw CEA files live on the private `live-data` branch. They must move to the private data repo before this repo goes public (docs/release.md).

## Data freshness
Daily 06:30 and 12:30 UTC; CEA posts each day's report the next day, sometimes later.

## Owner and status
Claude. New (M4). Published on the geographic basis (decision 0013).
