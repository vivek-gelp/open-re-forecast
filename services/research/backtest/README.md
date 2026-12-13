# backtest

## Purpose
Milestone 1 spike: 90-day day-ahead backtest of daily state solar+wind energy for RJ, GJ, TN vs persistence; 20% stop rule.

## Inputs
RE-FUSED panel, Open-Meteo archived ECMWF day-ahead forecasts, state points.

## Outputs
`out/scores.csv`, `out/daily.csv`, `out/summary.json` (verdict), `columns.txt`, `run.log`; published to the `spike-results` branch under `runs/<run id>/`.

## How to run and test
Runs on GitHub Actions (workflow `spike`) on push to an `m1-*` branch, or locally: `python -m services.research.backtest.run --out out`.

## Depends on
data/sources/re_fused, data/sources/open_meteo, layers/state_points, features/day_ahead, features/accuracy.

## How it fails
One state failing does not stop the others: its row in scores.csv carries the error. Check run.log first.

## Data freshness
n/a: one-off study (M1); inputs as of its run, listed in its output.

## Owner and status
Claude. Active (M1).
