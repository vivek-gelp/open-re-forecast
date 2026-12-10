"""GET /v1/weather/point?lat&lon[&start&end]  (contract weather/v1, point series per model; open, no token)."""
from __future__ import annotations

import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))  # Vercel does not put api/ on sys.path
from _common import load_grids, send  # noqa: E402, I001


def _bound(v: str | None, end: bool = False):
    """ISO time, or a plain date taken as that IST day (an end date includes the whole day)."""
    if not v:
        return None
    t = pd.Timestamp(v)
    if t.tzinfo is None:
        t = t.tz_localize("Asia/Kolkata")
        if end and len(v) == 10:
            t += pd.Timedelta(days=1)
    return t


def handle(q: dict) -> tuple[int, dict]:
    try:
        lat, lon = float(q["lat"]), float(q["lon"])
    except (KeyError, ValueError):
        return 400, {"error": "lat and lon required"}
    if not (6 <= lat <= 37 and 68 <= lon <= 98):
        return 400, {"error": "v1 covers India only (lat 6-37, lon 68-98)"}
    from layers.weather_grid import sample_series

    out = {"contract": "weather/v1", "lat": lat, "lon": lon, "licence": "ECMWF open data CC BY 4.0; NOAA GFS public domain",
           "models": {}}
    for name, g in load_grids().items():
        s = sample_series(g, lat, lon)
        start, end = _bound(q.get("start")), _bound(q.get("end"), end=True)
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
