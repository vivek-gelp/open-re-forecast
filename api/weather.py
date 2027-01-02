"""GET /v1/weather/point?lat&lon[&start&end]  (contract weather/v1, point series per model; open, no token).

Covers every region in _common.REGIONS (India, Europe). A plain start/end date is taken as that day in the
region's local time zone (IST for India, UTC for Europe); give ISO times with an offset to be exact.
"""
from __future__ import annotations

import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))  # Vercel does not put api/ on sys.path
from _common import coverage, load_grids, region_for, send  # noqa: E402, I001

TZ = {"in": "Asia/Kolkata", "eu": "UTC"}


def _bound(v: str | None, end: bool = False, tz: str = "Asia/Kolkata"):
    """ISO time, or a plain date taken as that local day (an end date includes the whole day)."""
    if not v:
        return None
    t = pd.Timestamp(v)
    if t.tzinfo is None:
        t = t.tz_localize(tz)
        if end and len(v) == 10:
            t += pd.Timedelta(days=1)
    return t


def handle(q: dict) -> tuple[int, dict]:
    try:
        lat, lon = float(q["lat"]), float(q["lon"])
    except (KeyError, ValueError):
        return 400, {"error": "lat and lon required"}
    region = region_for(lat, lon)
    if region is None:
        return 400, {"error": f"point outside coverage: {coverage()}"}
    try:
        start, end = _bound(q.get("start"), tz=TZ[region]), _bound(q.get("end"), end=True, tz=TZ[region])
    except (ValueError, TypeError):
        return 400, {"error": "start and end must be ISO times or YYYY-MM-DD"}
    from layers.weather_grid import sample_series

    out = {"contract": "weather/v1", "lat": lat, "lon": lon, "region": region,
           "licence": "ECMWF open data CC BY 4.0; NOAA GFS public domain", "models": {}}
    for name, g in load_grids(region).items():
        s = sample_series(g, lat, lon)
        s = s[(s.index >= start) if start is not None else slice(None)]
        s = s[(s.index < end) if end is not None else slice(None)]
        out["models"][name] = {"run": int(g["run"]), "valid_time": [t.isoformat() for t in s.index],
                               **{c: [None if np.isnan(v) else round(float(v), 1) for v in s[c]] for c in ("ghi_wm2", "ws100", "t2m_c")}}
    return (200, out) if out["models"] else (503, {"error": "weather grids not available"})


class handler(BaseHTTPRequestHandler):  # noqa: N801
    def do_GET(self):  # noqa: N802
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        status, body = handle(q)
        send(self, status, body, cache=300)
