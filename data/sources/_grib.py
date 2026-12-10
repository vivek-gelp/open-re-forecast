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
