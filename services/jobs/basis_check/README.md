# basis_check

## Purpose
A one-off check that settles which basis of the CEA daily RE report ("Generation", which is geographic and includes ISGS plants, or "State-Wise", the state control area) matches Grid-India PSP state solar and wind. It does this by comparing CEA with RE-FUSED over a window where both exist. The answer decides which CEA numbers can stand in for Grid-India when backup scores are computed.

## Inputs
CEA daily RE xlsx reports (via `data/sources/cea_re`) and the RE-FUSED state-day panel from Zenodo (Grid-India PSP derived). Default window: 2025-10-01 to 2025-11-15.

## Outputs
`out/basis_check.json`: for each state, basis and technology, the number of days, the mean CEA/PSP ratio, the mean absolute % difference and the correlation.

## How to run and test
Runs on GitHub Actions from a `spike/basis` branch: `python -m services.jobs.basis_check.run --out out`. Needs network access to gen-re.cea.gov.in and zenodo.org.

## Depends on
data/sources/cea_re, data/sources/re_fused, pandas.

## How it fails
A CEA day that returns 404 is listed in `cea_missing_days`. A RE-FUSED download error stops the run. A unit mismatch would show as a ratio near 1000 or 0.001; check `refused_units_column`.

## Owner and status
Claude. One-off spike for M4.
