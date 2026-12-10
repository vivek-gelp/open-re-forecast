"""GET /api/weather?lat&lon  (contract weather/v1, point series per model; open, no token)."""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

import numpy as np
from _common import load_grids, send  # noqa: I001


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
        out["models"][name] = {"run": int(g["run"]), "valid_time": [t.isoformat() for t in s.index],
                               **{c: [None if np.isnan(v) else round(float(v), 1) for v in s[c]] for c in ("ghi_wm2", "ws100", "t2m_c")}}
    return (200, out) if out["models"] else (503, {"error": "weather grids not available"})


class handler(BaseHTTPRequestHandler):  # noqa: N801
    def do_GET(self):  # noqa: N802
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        status, body = handle(q)
        send(self, status, body, cache=300)
