"""Model output comes as interval means (1 h for GFS, 3 h IFS, 6 h AIFS).

Solar: the clear-sky index k = mean GHI / mean clear-sky GHI over each model
interval is applied to 15-min clear-sky GHI (pvlib Ineichen), so coarse
intervals keep a realistic sunrise-to-sunset shape. Wind and temperature are
interpolated linearly in time. Output index: 15-min block starts in
Asia/Kolkata.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pvlib

IST = "Asia/Kolkata"


def _clearsky(lat, lon, index_utc):
    loc = pvlib.location.Location(lat, lon, tz="UTC")
    return loc.get_clearsky(index_utc, model="ineichen")["ghi"]


def to_15min(df: pd.DataFrame, lat: float, lon: float) -> pd.DataFrame:
    df = df.sort_index()
    idx = df.index if df.index.tz is not None else df.index.tz_localize("UTC")
    df = df.set_axis(idx)
    fine = pd.date_range(idx[0], idx[-1], freq="15min", inclusive="left")
    mid = fine + pd.Timedelta(minutes=7.5)
    cs_fine = _clearsky(lat, lon, mid).to_numpy()
    k = np.full(len(fine), np.nan)
    for t_end, row in df.iterrows():
        h = row.get("interval_h")
        if not np.isfinite(h) or not np.isfinite(row["ghi_wm2"]):
            continue
        m = (fine >= t_end - pd.Timedelta(hours=h)) & (fine < t_end)
        cs_mean = cs_fine[m].mean() if m.any() else 0.0
        k[m] = min(1.2, row["ghi_wm2"] / cs_mean) if cs_mean > 5 else 0.0
    ghi = np.clip(k * cs_fine, 0, None)
    num = df[["ws100", "t2m_c"]].astype(float)
    interp = num.reindex(num.index.union(mid)).interpolate(method="time", limit_area="inside").reindex(mid)
    out = pd.DataFrame({"ghi_wm2": ghi, "ghi_clearsky_wm2": cs_fine, "ws100": interp["ws100"].to_numpy(),
                        "t2m_c": interp["t2m_c"].to_numpy()}, index=fine.tz_convert(IST))
    return out
