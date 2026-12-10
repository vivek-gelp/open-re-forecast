"""Turn per-step cropped GRIB datasets into one compact grid file per model.

File: npz with lat, lon, valid_time (unix s), interval_h, ghi_wm2, ws100, t2m_c
(float16 for fields, shape [time, lat, lon]). GHI is the mean over the
interval ending at valid_time (ECMWF ssrd de-accumulated; GFS DSWRF
de-averaged), matching data/sources point series.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd


def _ghi(kind: str, steps: list[int], fields: dict) -> np.ndarray:
    out = np.full((len(steps),) + next(iter(fields.values())).shape, np.nan, dtype="float32")
    for i, s in enumerate(steps):
        if i == 0:
            continue
        if kind == "ecmwf":
            prev = steps[i - 1]
            out[i] = (fields[s] - fields[prev]) / ((s - prev) * 3600)
        else:  # gfs running average since last 6 h boundary
            h0 = 6 * ((s - 1) // 6)
            prev = fields[s - 1] if (s - 1) > h0 and (s - 1) in fields else 0.0
            out[i] = fields[s] * (s - h0) - prev * (s - 1 - h0)
    return np.clip(out, 0, None)


def build_grid(per_step: dict, run: datetime, kind: str, path: Path) -> Path:
    steps = sorted(per_step)
    ds0 = per_step[steps[0]]
    rad = "ssrd" if kind == "ecmwf" else "sdswrf"
    shape = ds0["u100"].values.squeeze().shape
    # a step without radiation (GFS analysis f000) counts as zero accumulation; its own interval is NaN anyway
    fields = {s: (per_step[s][rad].values.squeeze().astype("float32") if rad in per_step[s] else np.zeros(shape, "float32"))
              for s in steps}
    ghi = _ghi(kind, steps, fields)
    ws = np.stack([np.hypot(per_step[s]["u100"].values.squeeze(), per_step[s]["v100"].values.squeeze()) for s in steps])
    t2 = np.stack([per_step[s]["t2m"].values.squeeze() - 273.15 for s in steps])
    vt = np.array([(pd.Timestamp(run) + pd.Timedelta(hours=s)).timestamp() for s in steps])
    iv = np.array([np.nan] + [steps[i] - steps[i - 1] for i in range(1, len(steps))])
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, lat=ds0.latitude.values.astype("float32"), lon=ds0.longitude.values.astype("float32"),
                        valid_time=vt, interval_h=iv, ghi_wm2=ghi.astype("float16"), ws100=ws.astype("float16"),
                        t2m_c=t2.astype("float16"), run=np.array(pd.Timestamp(run).timestamp()),
                        published=np.array(pd.Timestamp.now(tz="UTC").timestamp()))
    return path


def load_grid(path) -> dict:
    with np.load(path) as z:
        return {k: z[k] for k in z.files}


def sample_series(g: dict, lat: float, lon: float) -> pd.DataFrame:
    """Nearest-cell series at (lat, lon) in the same shape as data/sources point series."""
    i = int(np.abs(g["lat"] - lat).argmin())
    lo = lon % 360 if g["lon"].max() > 180 else lon
    j = int(np.abs(g["lon"] - lo).argmin())
    idx = pd.to_datetime(g["valid_time"], unit="s", utc=True)
    return pd.DataFrame({"interval_h": g["interval_h"], "ghi_wm2": g["ghi_wm2"][:, i, j].astype(float),
                         "ws100": g["ws100"][:, i, j].astype(float), "t2m_c": g["t2m_c"][:, i, j].astype(float)}, index=idx)
