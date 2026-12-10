# accuracy

## Purpose
Score forecasts against actuals. Same code for the backtest and the public daily accuracy page.

## Inputs
Actual and forecast series.

## Outputs
`nmae`, `skill`, `score_table`.

## How to run and test
`python -m pytest features/accuracy`.

## Depends on
pandas, numpy.

## How it fails
All-NaN pairs return NaN, never zero error.

## Owner and status
Claude. Active (M1).
