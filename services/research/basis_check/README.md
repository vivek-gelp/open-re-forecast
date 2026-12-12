# basis_check

## Purpose
A one-off check that settles which basis of the CEA daily RE report ("Generation", which is geographic and includes ISGS plants, or "State-Wise", the state control area) matches RE-FUSED, the truth the live forecast was calibrated on. It compares the two over a window where both exist. The answer decides which CEA numbers are used for live scoring.

## Inputs
CEA daily RE xlsx reports (via `data/sources/cea_re`) and the RE-FUSED state-day panel from Zenodo. Default window: 2025-10-01 to 2025-11-15.

## Outputs
`out/basis_check.json`: for each state, basis and technology, the number of days, the mean CEA/PSP ratio, the mean absolute % difference and the correlation.

## How to run and test
Runs on GitHub Actions from a `spike/basis` branch: `python -m services.research.basis_check.run --out out`. Needs network access to gen-re.cea.gov.in and zenodo.org.

## Depends on
data/sources/cea_re, data/sources/re_fused, pandas.

## How it fails
A CEA day that returns 404 is listed in `cea_missing_days`. A dropped connection is retried three times. A day that fails its own checks (layout or totals) is listed in `cea_failed_check_days` and the run carries on, since this is research, not ingest. A RE-FUSED download error stops the run. A unit mismatch would show as a ratio near 1000 or 0.001; check `refused_units_column`.

## Data freshness
n/a: one-off study (decision 0013).

## Owner and status
Claude. One-off spike for M4. Result: geographic basis = RE-FUSED exactly (decision 0013).
