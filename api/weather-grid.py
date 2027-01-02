"""GET /v1/weather/grid?valid_time&bbox=minlon,minlat,maxlon,maxlat[&vars=ghi,t2m,ws100][&model=ifs]  (contract weather/v1).

The region (India or Europe) is the one that holds the centre of the bbox.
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

VARS = {"ghi": "ghi_wm2", "t2m": "t2m_c", "ws100": "ws100"}
MAX_CELLS = 40_000
LICENCE = {"ifs": "CC BY 4.0, ECMWF", "aifs": "CC BY 4.0, ECMWF", "gfs": "Public domain, NOAA"}


def handle(q: dict) -> tuple[int, dict]:
    try:
        t = pd.Timestamp(q["valid_time"])
        t = t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")
        minlon, minlat, maxlon, maxlat = (float(x) for x in q["bbox"].split(","))
        names = [v.strip() for v in q.get("vars", "ghi,t2m,ws100").split(",") if v.strip()]
    except (KeyError, ValueError):
        return 400, {"error": "valid_time (ISO 8601) and bbox=minlon,minlat,maxlon,maxlat required"}
    if any(n not in VARS for n in names) or not (minlon < maxlon and minlat < maxlat):
        return 400, {"error": f"vars must be among {sorted(VARS)}; bbox min must be below max"}
    region = region_for((minlat + maxlat) / 2, (minlon + maxlon) / 2)
    if region is None:
        return 400, {"error": f"bbox centre outside coverage: {coverage()}"}
    grids = load_grids(region)
    model = q.get("model", "ifs" if "ifs" in grids else next(iter(grids), ""))
    if model not in grids:
        return 503, {"error": f"model {model!r} not available; have {sorted(grids)}"}
    g = grids[model]
    vt = g["valid_time"]
    k = int(np.abs(vt - t.timestamp()).argmin())
    if abs(vt[k] - t.timestamp()) > 3 * 3600:
        return 422, {"error": "valid_time outside this run", "first": pd.Timestamp(vt[0], unit="s", tz="UTC").isoformat(),
                     "last": pd.Timestamp(vt[-1], unit="s", tz="UTC").isoformat()}
    lon = np.where(g["lon"] > 180, g["lon"] - 360, g["lon"])
    li, lj = np.where((g["lat"] >= minlat) & (g["lat"] <= maxlat))[0], np.where((lon >= minlon) & (lon <= maxlon))[0]
    if li.size == 0 or lj.size == 0:
        return 400, {"error": f"bbox has no cells; coverage: {coverage()}"}
    if li.size * lj.size > MAX_CELLS:
        return 400, {"error": f"bbox too large ({li.size * lj.size} cells, max {MAX_CELLS})"}
    sub = np.ix_(li, lj)
    out = {"contract": "weather/v1", "region": region, "source": model, "licence": LICENCE.get(model, ""),
           "run_time": pd.Timestamp(float(g["run"]), unit="s", tz="UTC").isoformat(),
           "valid_time": pd.Timestamp(vt[k], unit="s", tz="UTC").isoformat(),
           "as_of": pd.Timestamp(float(g["run"]), unit="s", tz="UTC").isoformat(),
           "interval_h": None if np.isnan(g["interval_h"][k]) else float(g["interval_h"][k]),
           "note": "ghi is the mean over the interval ending at valid_time",
           "lat": [round(float(x), 3) for x in g["lat"][li]], "lon": [round(float(x), 3) for x in lon[lj]], "fields": {}}
    for n in names:
        a = g[VARS[n]][k][sub].astype(float)
        out["fields"][n] = [[None if np.isnan(v) else round(v, 1) for v in row] for row in a]
    return 200, out


class handler(BaseHTTPRequestHandler):  # noqa: N801
    def do_GET(self):  # noqa: N802
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        status, body = handle(q)
        send(self, status, body, cache=300)
