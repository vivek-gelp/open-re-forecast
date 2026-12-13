# state_points

## Purpose
Where each state's solar and wind sit: cluster points used to turn weather into state output.

## Inputs
Hand-picked cluster centres (spike). From M6: the globe's plants API, capacity weighted.

## Outputs
`POINTS[state_code][tech]` list of (lat, lon); `points_for(state, tech)`.

## How to run and test
Covered by backtest runs.

## Depends on
None.

## How it fails
Wrong or missing cluster skews a state's forecast; check the state's per-tech skill in the accuracy table.

## Data freshness
Static cluster points, changed only when capacity moves to new areas (by hand, reviewed).

## Owner and status
Claude. Stopgap for M1.
