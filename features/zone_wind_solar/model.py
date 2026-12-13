"""Zone wind and solar model.

Inputs are the 3-hourly fields of one 00Z run at steps 21..48 (100 m wind speed and GHI
as the mean over the interval ending at the step), on 0.5 deg cells inside the zone box.

Hourly features for the hour starting at t (UTC):
- wind: a generic turbine power curve applied to the wind speed at t+30 min, linearly
  interpolated between steps;
- solar: the interval-mean GHI shaped within its 3 h interval by the clear-sky cosine of
  the solar zenith angle, in kW/m2.

The target is the capacity factor (actual MW / installed MW of that month). Per tech the
model is a non-negative least-squares fit of the capacity factor on the cell features,
so each cell gets a weight >= 0 (where the turbines and panels are, in effect). The MW
forecast is the predicted capacity factor times the latest installed capacity.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd
from scipy.optimize import nnls

MODEL_VERSION = "zone-ws-1.0"
TECHS = ("wind_onshore", "wind_offshore", "solar")
FEATURE_OF = {"wind_onshore": "wind", "wind_offshore": "wind", "solar": "solar"}
HOURS = range(21, 48)  # hour starts after run time covered by steps 21..48


def power_curve(ws: np.ndarray, cut_in: float = 3.0, rated: float = 12.0, cut_out: float = 25.0) -> np.ndarray:
    ws = np.asarray(ws, dtype="float64")
    cf = np.clip((ws ** 3 - cut_in ** 3) / (rated ** 3 - cut_in ** 3), 0.0, 1.0)
    cf[(ws < cut_in) | (ws >= cut_out) | ~np.isfinite(ws)] = 0.0
    return cf


def cos_zenith(times: pd.DatetimeIndex, lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """Cosine of the solar zenith angle, clipped at 0, shape [time, cell] (NOAA low-precision formulas)."""
    t = pd.DatetimeIndex(times).tz_convert("UTC") if pd.DatetimeIndex(times).tz is not None else pd.DatetimeIndex(times)
    doy = t.dayofyear.values.astype(float)
    hour = (t.hour.values + t.minute.values / 60.0).astype(float)
    g = 2 * np.pi / 365.0 * (doy - 1 + (hour - 12) / 24)
    decl = (0.006918 - 0.399912 * np.cos(g) + 0.070257 * np.sin(g) - 0.006758 * np.cos(2 * g) + 0.000907 * np.sin(2 * g)
            - 0.002697 * np.cos(3 * g) + 0.00148 * np.sin(3 * g))
    eqt = 229.18 * (0.000075 + 0.001868 * np.cos(g) - 0.032077 * np.sin(g) - 0.014615 * np.cos(2 * g) - 0.040849 * np.sin(2 * g))
    tst = hour[:, None] * 60 + eqt[:, None] + 4 * np.asarray(lon)[None, :]
    ha = np.deg2rad(tst / 4 - 180)
    la = np.deg2rad(np.asarray(lat))[None, :]
    cz = np.sin(la) * np.sin(decl[:, None]) + np.cos(la) * np.cos(decl[:, None]) * np.cos(ha)
    return np.clip(cz, 0.0, None)


def select_cells(lat: np.ndarray, lon: np.ndarray, box) -> tuple[np.ndarray, np.ndarray]:
    """(i, j) grid indices of the cells inside box = (lat_min, lat_max, lon_min, lon_max)."""
    la0, la1, lo0, lo1 = box
    ii, jj = np.meshgrid(np.arange(len(lat)), np.arange(len(lon)), indexing="ij")
    m = (lat[ii] >= la0) & (lat[ii] <= la1) & (lon[jj] >= lo0) & (lon[jj] <= lo1)
    return ii[m], jj[m]


def sample_cells(lat: np.ndarray, lon: np.ndarray, cell_lat, cell_lon) -> tuple[np.ndarray, np.ndarray]:
    """Nearest grid indices for given cell centres (lets a 0.25 deg live grid serve a 0.5 deg model)."""
    i = np.abs(lat[None, :] - np.asarray(cell_lat)[:, None]).argmin(1)
    j = np.abs(lon[None, :] - np.asarray(cell_lon)[:, None]).argmin(1)
    return i, j


def hourly_features(run: pd.Timestamp, steps: np.ndarray, ws: np.ndarray, ghi: np.ndarray,
                    cell_lat: np.ndarray, cell_lon: np.ndarray) -> tuple[pd.DatetimeIndex, np.ndarray, np.ndarray]:
    """ws, ghi: [step, cell] at the 3-hourly steps. Returns hour starts, wind [hour, cell], solar [hour, cell]."""
    run = pd.Timestamp(run).tz_convert("UTC") if pd.Timestamp(run).tzinfo else pd.Timestamp(run, tz="UTC")
    steps = np.asarray(steps, dtype=float)
    hrs = np.array(list(HOURS), dtype=float)
    times = pd.DatetimeIndex([run + pd.Timedelta(hours=h) for h in hrs])
    # wind at the middle of the hour
    mid = hrs + 0.5
    wind = np.stack([power_curve(np.interp(mid, steps, ws[:, c].astype("float64"))) for c in range(ws.shape[1])], axis=1)
    # solar: interval mean of the 3 h interval holding the hour, shaped by clear-sky cosine
    k = np.searchsorted(steps, hrs + 1, side="left")  # step index whose interval (steps[k-1], steps[k]] holds the hour
    cz_hour = cos_zenith(times + pd.Timedelta(minutes=30), cell_lat, cell_lon)
    solar = np.zeros((len(hrs), ws.shape[1]))
    for n, kk in enumerate(k):
        if kk <= 0 or kk >= len(steps):
            continue
        lo, hi = steps[kk - 1], steps[kk]
        sub = pd.DatetimeIndex([run + pd.Timedelta(hours=x + 0.5) for x in np.arange(lo, hi)])
        cz_mean = cos_zenith(sub, cell_lat, cell_lon).mean(0)
        g = np.nan_to_num(ghi[kk].astype("float64"))
        with np.errstate(divide="ignore", invalid="ignore"):
            shaped = np.where(cz_mean > 1e-3, g * cz_hour[n] / cz_mean, 0.0)
        solar[n] = np.clip(shaped, 0, 1400) / 1000.0
    return times, wind, solar


@dataclass
class ZoneModel:
    zone: str
    tech: str
    cell_lat: list[float]
    cell_lon: list[float]
    weights: list[float]
    installed_mw: float
    installed_as_of: str
    trained_from: str
    trained_to: str
    n_hours: int
    model_version: str = MODEL_VERSION
    backtest: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        d = asdict(self)
        d["cell_lat"] = [round(x, 3) for x in self.cell_lat]
        d["cell_lon"] = [round(x, 3) for x in self.cell_lon]
        d["weights"] = [round(x, 6) for x in self.weights]
        return d


def fit(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Non-negative weights; rows with a missing target are dropped."""
    ok = np.isfinite(y) & np.isfinite(X).all(1)
    if ok.sum() < 48:
        raise ValueError(f"only {int(ok.sum())} usable hours")
    w, _ = nnls(X[ok], y[ok], maxiter=50 * X.shape[1])
    return w


def predict(X: np.ndarray, weights) -> np.ndarray:
    return np.clip(X @ np.asarray(weights), 0.0, 1.0)
