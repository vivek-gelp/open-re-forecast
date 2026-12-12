# satellite

## Purpose
Geostationary satellite imagery for the 0-6 h cloud nowcast.

## Inputs
EUMETSAT Indian Ocean Data Coverage (Meteosat), INSAT-3D/3DR via MOSDAC, Open Climate Fix archive on Hugging Face for training/replay.

## Outputs
Raw image tiles with fetch log; cloud-index rasters per 15 min for India.

## How to run and test
Planned.

## Depends on
satpy, xarray.

## How it fails
Feed gaps at eclipse season and outages: nowcast falls back to NWP and says so on the page.

## Data freshness
Every 15 min. EUMETSAT and MOSDAC terms to be read before use; OCF archive licence to confirm.

## Owner and status
Planned, no code yet. Claude. Planned (M3, M7).
