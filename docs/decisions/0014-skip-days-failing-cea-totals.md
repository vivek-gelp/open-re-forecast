# 0014: Skip and list a CEA day that fails its own totals

Date: 11 Dec 2026. Status: decided (Claude, review thread's can-wait item on PR 15).

## Rule being changed
CLAUDE.md says ingest validates "row counts, required fields and ranges" and stops on failure. Until now, a CEA report whose own figures did not add up stopped the whole truth run.

## Why
The basis check (decision 0013) found two such days in 46: 14 and 15 Nov 2025, where the Generation sheet's regions add up to about 6 MU more than its All India row. The job re-reads the last 10 days on every run. So a single bad day would stop scoring, for every state, for 10 days in a row, though the other 9 days are fine.

## Decision
- `parse_report` raises `TotalsError`, a kind of `ParseError`, when a row, a region or All India doesn't add up.
- `truth_ingest` keeps that file raw, doesn't use the day, and lists it in `truth.unverified_days` with the reason. The page and the API never score it.
- These still stop the run, as before:
  - 3 or more reports in the 10-day window failing their totals (`MAX_BAD_TOTALS`), or every fetched report failing them. Either points to a format change rather than an odd day. The 2 bad days in 46 found so far would pass. Without this limit, a format change would be skipped quietly one day at a time for up to 10 days;
  - any other parse error: unknown state name, wrong date, missing column, an unexpected count of regions or states;
  - an out-of-range value.

## What stays true
No unchecked number is scored. The change only stops one bad report from blocking the good ones.
