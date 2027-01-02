"""GET /api/plant-forecast  (contract plant-forecast/v1; Bearer token from PLANT_API_TOKENS)."""
from __future__ import annotations

import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))  # Vercel does not put api/ on sys.path
from _common import authorized, load_grids, send  # noqa: E402, I001


def handle(q: dict, headers) -> tuple[int, dict]:
    if not authorized(headers):
        return 401, {"error": "missing or invalid Bearer token"}
    try:
        lat, lon = float(q["lat"]), float(q["lon"])
        ac, dc = float(q["capacity_ac_kw"]), float(q.get("capacity_dc_kwp", q["capacity_ac_kw"]))
        tilt, az = float(q.get("tilt", 20)), float(q.get("azimuth", 180))
        tracking = q.get("tracking", "fixed")
        start, end = q["start"], q.get("end", q["start"])
    except (KeyError, ValueError) as exc:
        return 400, {"error": f"bad or missing parameter: {exc}"}
    if not (6 <= lat <= 37 and 68 <= lon <= 98):
        return 400, {"error": "v1 covers India only (lat 6-37, lon 68-98)"}
    if tracking not in ("fixed", "single_axis") or ac <= 0 or dc <= 0:
        return 400, {"error": "tracking must be fixed or single_axis; capacities must be positive"}
    if q.get("plant_ref"):
        return 501, {"error": "calibrated tier not enabled yet; omit plant_ref for the physics tier"}
    from features.plant_forecast import plant_forecast

    grids = load_grids("in")  # plant-forecast/v1 is India-only (IST blocks)
    if not grids:
        return 503, {"error": "weather grids not available"}
    issue = pd.Timestamp(max(float(g["run"]) for g in grids.values()), unit="s", tz="UTC")
    out = plant_forecast(grids, lat, lon, ac, dc, tilt, az, tracking, start, end, issue)
    # issue_time is the newest model run; published_at is when our job wrote the grids (the audit-trail time)
    pub = [float(g["published"]) for g in grids.values() if "published" in g]
    out["published_at"] = pd.Timestamp(max(pub), unit="s", tz="UTC").isoformat() if pub else None
    n_days = (pd.Timestamp(end) - pd.Timestamp(start)).days + 1
    if len(out["blocks"]) != 96 * n_days:
        return 422, {"error": f"forecast covers {len(out['blocks'])} blocks, need {96 * n_days}; request dates within the next 2 days"}
    return 200, out


class handler(BaseHTTPRequestHandler):  # noqa: N801 - Vercel entry point name
    def do_GET(self):  # noqa: N802
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        status, body = handle(q, self.headers)
        send(self, status, body)
