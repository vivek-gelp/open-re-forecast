# weather/v1 (served to renewables-globe)

The globe asked for an hourly regular lat/lon grid of GHI W/m2, 2 m temperature C and 100 m wind m/s for a valid time (ECMWF IFS 0.25 deg; steps 0-24 at minimum).

`GET {FORECAST_API_URL}/v1/weather/grid?valid_time=ISO8601&bbox=minlon,minlat,maxlon,maxlat&vars=ghi,t2m,ws100`
Returns a compact JSON grid (or a link to a cached Zarr/COG file for large boxes) with `source`, `run_time`, `valid_time`, `as_of`, licence "CC BY 4.0, ECMWF".
Point series: `GET /v1/weather/point?lat&lon&start&end`. Status: to build in M8; the globe keeps its stopgap feed until then.
