# grid_india

## Purpose
Fetch Grid-India daily Power Supply Position reports and 15-min all-India data: the actuals the public accuracy page scores against.

## Inputs
grid-india.in daily PSP files (PDF/XLS).

## Outputs
Raw files with fetch log; cleaned state-day table (solar, wind, demand met, shortage) and all-India 15-min table.

## How to run and test
Fetching runs on a computer in India via `services/jobs/grid_india_pc` (Grid-India refuses cloud servers) and uploads raw files to the private repo `open-re-truth-raw`. The parser comes next, with tests on the first real uploaded files copied into `samples/`.

## Depends on
requests, pandas, pdfplumber.

## How it fails
Format changes are the main risk: ingest validates row counts and checks extracted totals against the report's own all-India totals, and stops on mismatch.

## Data freshness
Daily, previous day, published next morning. No open licence stated: publish derived numbers with attribution only.

## Owner and status
Planned, no code yet. Claude. M4: fetch in place (grid_india_pc); parser next.
