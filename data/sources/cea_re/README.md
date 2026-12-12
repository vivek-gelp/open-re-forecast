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

Safeguards before scoring:
- Names map to state codes through a fixed table (`states.py`), and an unknown name raises `UnknownState`. Daman & Diu and Dadra & Nagar Haveli map to IN-DH whether they print as one row or two. Codes follow ISO 3166-2:IN as updated 23 Nov 2023 (IN-CG, IN-OD, IN-TS, IN-UK), the same as the globe's plants/v1.
- `parse_report(..., expect_date=)` stops if the file prints a different day.
- A wholly blank row is skipped as missing, not read as zeros, so the region totals check catches it.
- Some days come in a different layout: one flat `Sheet1` with no region or All India totals. 14 Oct 2025 is an example, kept as a sample. That layout cannot be checked, so `parse_report` raises `LayoutError` (a kind of `ParseError`) and the day is not used.
- Scoring uses the geographic basis (the `Generation` sheet). It matches RE-FUSED exactly (decision 0013). The control-area basis is kept but not scored: Rajasthan solar on 9 Dec was 159.4 MU on one and 34.76 MU on the other.
- On some days the sheet's own totals don't add up (14 and 15 Nov 2025: regions add to about 6 MU more than All India). `parse_report` raises `TotalsError` (a kind of `ParseError`) for those days. Ingest skips and lists them (decision 0014).

## Data freshness
Daily, for the previous day. Covers 2026-05 back at least (older dates untested). No open licence is stated: publish derived numbers only, with attribution to CEA, and keep the raw files out of any public repo.

## Owner and status
Claude. New (M4 backup source). Not yet wired into scoring.
