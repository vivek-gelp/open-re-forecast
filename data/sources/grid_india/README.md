# grid_india

## Purpose
Fetch Grid-India daily Power Supply Position reports and 15-min all-India data: the actuals the public accuracy page scores against.

## Inputs
grid-india.in daily PSP files (PDF/XLS).

## Outputs
Raw files with fetch log; cleaned state-day table (solar, wind, demand met, shortage) and all-India 15-min table.

## How to run and test
Planned. Parser tests will run on real sample files kept in `samples/`.

## Depends on
requests, pandas, pdfplumber.

## How it fails
Format changes are the main risk: ingest validates row counts and checks extracted totals against the report's own all-India totals, and stops on mismatch.

## Data freshness
Daily, previous day, published next morning. No open licence stated: publish derived numbers with attribution only.

## Owner and status
Claude. Planned (M4).
