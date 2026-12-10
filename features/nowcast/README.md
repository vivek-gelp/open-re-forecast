# nowcast

## Purpose
0-6 h solar nowcast per state from satellite cloud motion (starting from Open Climate Fix Cloudcasting), refreshed every 15 min.

## Inputs
`data/sources/satellite`, latest NWP for blending.

## Outputs
Per-state 15-min solar MW for the next 6 h with p10/p90.

## How to run and test
Planned.

## Depends on
satellite source, model weights.

## How it fails
Stale imagery: falls back to NWP and labels it.

## Owner and status
Claude. Planned (M3 replay, M7 live).
