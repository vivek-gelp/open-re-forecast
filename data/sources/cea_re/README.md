# cea_re

## Purpose
CEA's Daily Renewable Generation Report: state-day wind, solar and other RE energy (MU net). This is the backup truth for scoring (decision 0011): it is reachable from GitHub's servers, unlike Grid-India. It is also a cross-check on Grid-India PSP numbers.

## Inputs
`https://gen-re.cea.gov.in/renewables/public/uploads/dailyReport/excel/Report-YYYY-MM-DD.xlsx`, linked from cea.nic.in/reports/external/daily-renewable. A PDF with the same name sits under `.../dailyReport/pdf/`.

## Outputs
- `fetch_day(date, raw_dir)` saves the xlsx untouched at `raw_dir/cea_re/YYYY/MM/` with a `.json` manifest (URL, fetch time, size, sha256). It returns None when the report isn't published yet.
- `parse_report(path)` returns one row per state, region and All India, for each of two bases: `geographic` (sheet "Generation", which includes central ISGS plants in the state) and `state_control_area` (sheet "State-Wise", which excludes them). Fields: `wind_mu`, `solar_mu`, `other_re_mu`, `total_re_mu`, `level`, `basis`, `country_code`, `source_id`, `as_of`.

## How to run and test
`python -m pytest -q data/sources/cea_re`. Samples are real reports for 2026-12-09, 2026-12-08 and 2026-05-24, fetched from GitHub Actions (spike run 48601684725).

## Depends on
requests, openpyxl.

## How it fails
`ParseError` stops ingest when:
- a sheet is missing
- the header row has moved
- a value isn't numeric
- wind + solar + others doesn't equal the printed total
- the states don't add up to their region
- the regions don't add up to All India
- the state count falls outside 30 to 45

A 404 means the report isn't out yet. Reports appear the next day; the time has not been measured yet.

Which basis matches Grid-India's PSP state figures has not been checked yet. Compare them once the first PSP files arrive, before backup scores are mixed with Grid-India scores.

## Data freshness
Daily, for the previous day. Covers 2026-05 back at least (older dates untested). No open licence is stated: publish derived numbers only, with attribution to CEA, and keep the raw files out of any public repo.

## Owner and status
Claude. New (M4 backup source). Not yet wired into scoring.
