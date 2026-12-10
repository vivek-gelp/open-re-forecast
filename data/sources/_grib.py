"""Shared GRIB helper for weather source adapters: read fields and sample them at points."""
from __future__ import annotations

import warnings

import numpy as np
import xarray as xr


def open_fields(path) -> xr.Dataset:
    import cfgrib

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        dss = cfgrib.open_datasets(str(path), backend_kwargs={"indexpath": ""})
    out = {}
    for ds in dss:
        for name, da in ds.data_vars.items():
            key = {"t": "t2m"}.get(name, name) if "heightAboveGround" in da.coords and name == "t" else name
            if name == "t" and "surface" in da.coords:
                continue
            out[key] = da.drop_vars([c for c in da.coords if c not in ("latitude", "longitude", "step", "time", "valid_time")],
                                   errors="ignore")
    return xr.Dataset(out)


def sample_points(ds: xr.Dataset, points: list[tuple[float, float]]) -> dict:
    """Nearest grid value at each (lat, lon). Longitudes in 0..360 or -180..180 both handled."""
    lons = ds.longitude.values
    res = {}
    for lat, lon in points:
        lo = lon % 360 if lons.max() > 180 else lon
        sel = ds.sel(latitude=lat, longitude=lo, method="nearest")
        res[(lat, lon)] = {k: float(np.asarray(v.values).squeeze()) for k, v in sel.data_vars.items()}
    return res


INDIA_BBOX = (6.0, 37.0, 68.0, 98.0)  # lat_min, lat_max, lon_min, lon_max


def crop(ds: xr.Dataset, bbox=INDIA_BBOX, stride: int = 1) -> xr.Dataset:
    """Crop to a lat/lon box (works for 0..360 or -180..180 longitudes and either latitude order)."""
    la0, la1, lo0, lo1 = bbox
    lat = ds.latitude
    lat_sl = slice(la1, la0) if float(lat[0]) > float(lat[-1]) else slice(la0, la1)
    out = ds.sel(latitude=lat_sl, longitude=slice(lo0 % 360 if ds.longitude.max() > 180 else lo0, lo1))
    return out.isel(latitude=slice(None, None, stride), longitude=slice(None, None, stride))
