# probe

## Purpose
Check from GitHub Actions which live data hosts answer (ECMWF open data, NOAA GFS, DWD ICON, CEA, Grid-India, NPP, MERIT, Open-Meteo satellite) and keep small raw samples for writing parsers and tests.

## Inputs
Public URLs listed in `run.py`.

## Outputs
`probe.json` (status, bytes, errors, file links found on each page) and `samples/`.

## How to run and test
`spike` workflow with job `services.research.probe.run`, or locally with network.

## Depends on
requests, ecmwf-opendata.

## How it fails
Each host is tried on its own; one failure is recorded and the rest continue.

## Data freshness
n/a: reachability probe, run by hand.

## Owner and status
Claude. Active (M2/M4 setup).
