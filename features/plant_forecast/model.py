"""Physics-tier plant forecast.

For each weather model grid: nearest-cell series -> 15-min clear-sky-shaped GHI
(layers/weather_points) -> Erbs split -> plane-of-array (fixed tilt/azimuth or
single-axis tracker, pvlib) -> PVWatts DC with cell temperature -> 14% system
losses -> clipped at AC capacity. Models are averaged; p10/p90 = p50 x (1 -/+ 0.25)
widened by model spread, capped at AC capacity. Wind plants are not in v1.
The calibrated (paid) tier will fit a per-plant correction on the customer's
own meter data (plant_ref) and is not enabled here.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pvlib

from layers.weather_grid import sample_series
from layers.weather_points import to_15min

CONTRACT = "plant-forecast/v1"
MODEL_VERSION = "plant-physics-0.1"
BAND = 0.25
LOSSES = 0.14
GAMMA = -0.0035


def _ac_mw(w15: pd.DataFrame, lat, lon, dc_kwp, ac_kw, tilt, azimuth, tracking) -> pd.Series:
    t_utc = w15.index.tz_convert("UTC") + pd.Timedelta(minutes=7.5)
    sp = pvlib.solarposition.get_solarposition(t_utc, lat, lon)
    ghi = w15["ghi_wm2"].to_numpy()
    erbs = pvlib.irradiance.erbs(ghi, sp["zenith"].to_numpy(), t_utc)
    dni, dhi = np.nan_to_num(erbs["dni"]), np.nan_to_num(erbs["dhi"])
    if tracking == "single_axis":
        tr = pvlib.tracking.singleaxis(sp["apparent_zenith"], sp["azimuth"], axis_tilt=0, axis_azimuth=180,
                                       max_angle=55, backtrack=True, gcr=0.35)
        surf_tilt, surf_az = tr["surface_tilt"].fillna(0).to_numpy(), tr["surface_azimuth"].fillna(180).to_numpy()
    else:
        surf_tilt, surf_az = np.full(len(ghi), tilt), np.full(len(ghi), azimuth)
    poa = pvlib.irradiance.get_total_irradiance(surf_tilt, surf_az, sp["apparent_zenith"].to_numpy(), sp["azimuth"].to_numpy(),
                                                dni, ghi, dhi, albedo=0.2)["poa_global"]
    poa = np.nan_to_num(np.asarray(poa, float))
    tcell = pvlib.temperature.faiman(poa, w15["t2m_c"].to_numpy(), 1.0)
    dc = pvlib.pvsystem.pvwatts_dc(poa, tcell, dc_kwp * 1000, GAMMA) / 1000  # kW
    ac = np.clip(dc * (1 - LOSSES), 0, ac_kw)
    return pd.Series(ac / 1000, index=w15.index)  # MW


def plant_forecast(grids: dict, lat: float, lon: float, capacity_ac_kw: float, capacity_dc_kwp: float, tilt: float,
                   azimuth: float, tracking: str, start: str, end: str, issue_time: pd.Timestamp) -> dict:
    per = {}
    for name, g in grids.items():
        w = to_15min(sample_series(g, lat, lon), lat, lon)
        per[name] = _ac_mw(w, lat, lon, capacity_dc_kwp, capacity_ac_kw, tilt, azimuth, tracking)
    f = pd.DataFrame(per)
    day0, day1 = pd.Timestamp(start, tz="Asia/Kolkata"), pd.Timestamp(end, tz="Asia/Kolkata") + pd.Timedelta(days=1)
    f = f[(f.index >= day0) & (f.index < day1)]
    cap = capacity_ac_kw / 1000
    p50 = f.mean(axis=1)
    p10 = np.minimum(p50 * (1 - BAND), f.min(axis=1)).clip(lower=0)
    p90 = np.minimum(np.maximum(p50 * (1 + BAND), f.max(axis=1)), cap)
    blocks = [{"start": ts.isoformat(), "block": int(ts.hour * 4 + ts.minute // 15 + 1), "p10_mw": round(float(a), 4),
               "p50_mw": round(float(b), 4), "p90_mw": round(float(c), 4)} for ts, a, b, c in zip(f.index, p10, p50, p90, strict=True)]
    issued = pd.Timestamp(issue_time).tz_convert("Asia/Kolkata").isoformat()
    return {"contract": CONTRACT, "model_version": MODEL_VERSION, "issue_time": issued,
            "source": "Weather: " + ", ".join(sorted(grids)) + " (ECMWF open data CC BY 4.0; NOAA GFS). Physics: pvlib.",
            "tier": "physics",
            "band_method": f"provisional: p50 +/-{int(BAND * 100)}% widened by model spread; NOT calibrated percentiles",
            "blocks": blocks}
