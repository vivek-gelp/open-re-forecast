# state_capacity

## Purpose
Installed solar and wind capacity per state, used to scale the forecast to MW.

## Inputs
MNRE state-wise installed RE capacity report (`capacity.csv`, one row per state and technology, with source URL and as-of date). Updated by hand monthly until an MNRE parser lands.

## Outputs
`load()` table; `capacity_mw(state_code, technology)`.

## How to run and test
`python -m pytest layers/state_capacity`.

## Depends on
pandas.

## How it fails
Non-positive or duplicate rows raise ValueError at load. A stale as-of date under-forecasts fast-growing states; the site shows the as-of date.

## Data freshness
MNRE state-wise capacity, updated by hand monthly; `as_of` in capacity.csv says how old it is.

## Owner and status
Claude. Active (M2). Current data: MNRE, as on 31 Oct 2026.
