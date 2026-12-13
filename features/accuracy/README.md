# accuracy

## Purpose
Score forecasts against actuals. Same code for the backtest and the public daily accuracy page.

## Inputs
Actual and forecast series.

## Outputs
`nmae`, `skill` and `score_table`. `live.py` adds `forecast_table`, `pick` and `daily_scores`. They pair each kept live forecast with truth, day-ahead (issued on D-1, IST) and D+2 (issued on D-2), using D-2 persistence as the baseline.

## How to run and test
`python -m pytest features/accuracy`.

## Depends on
pandas, numpy.

## How it fails
All-NaN pairs return NaN, never zero error. A forecast issued earlier than its horizon's issue day is never used for that horizon. A day without truth is left out, not counted as zero.

## Data freshness
Daily, after the `truth` run ingests the CEA report (usually the morning after the day, sometimes later).

## Owner and status
Claude. Active (M1).
