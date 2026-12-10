# weather/v1 (served to renewables-globe)

The globe asked for an hourly regular lat/lon grid of GHI W/m2, 2 m temperature C and 100 m wind m/s for a valid time (ECMWF IFS 0.25 deg; steps 0-24 at minimum).

`GET {FORECAST_API_URL}/v1/weather/grid?valid_time=ISO8601&bbox=minlon,minlat,maxlon,maxlat&vars=ghi,t2m,ws100`
Returns a compact JSON grid (or a link to a cached Zarr/COG file for large boxes) with `source`, `run_time`, `valid_time`, `as_of`, licence "CC BY 4.0, ECMWF".
Point series: `GET /v1/weather/point?lat&lon[&start&end]` (dates are IST days; returns every model's series: `models.<model>.valid_time`, `ghi_wm2`, `ws100`, `t2m_c`).

Grid response (built, M8): `{contract, source (model), licence, run_time, valid_time (nearest step, within 3 h), as_of, interval_h, note, lat[], lon[], fields: {ghi|t2m|ws100: [[row per lat]]}}`. Optional `model=ifs|aifs|gfs` (default ifs). Grids are 3-hourly (IFS, GFS) or 6-hourly (AIFS), not hourly; GHI is the mean over the interval ending at valid_time. Grid spacing: IFS/AIFS 0.25 deg, GFS 0.5 deg (0.25 deg sampled every second cell). Boxes above 40,000 cells are refused (400); a valid_time outside the run returns 422 with the run's first and last time. Large-box Zarr/COG links come at the scale trigger in docs/scale.md.

Status: built on branch m8-apis; served from the production site once merged. No rate limit yet (M9).
