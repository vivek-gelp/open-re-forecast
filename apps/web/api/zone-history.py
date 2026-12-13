"""GET /v1/zone-forecast/history?zone=DE[&from=YYYY-MM-DD][&to=YYYY-MM-DD]  (contract zone-forecast/v1, history; open).

Our past day-ahead forecasts for one zone, hour by hour, for model training and honest backtests:
- "hindcast" hours (from April 2025): the walk-forward backtest, i.e. what the model would have said each morning from
  that day's archived 00Z weather, fitted only on earlier months (features/zone_wind_solar/hindcast/<zone>.json);
- "issued" hours: the forecasts actually published, as issued (the last 90 runs kept on the site).
Issued hours replace hindcast hours where both exist. At most 400 days per call. No actuals are served.
"""
from __future__ import annotations

import re
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))  # Vercel does not put api/ on sys.path
from _common import DATA_DIR, load_json, send  # noqa: E402, I001

ALIASES = {"DE-LU": "DE", "DK1": "DK", "DK2": "DK"}
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ZONE = re.compile(r"^[A-Z]{2}$")
TECHS = ("wind_onshore_mw", "wind_offshore_mw", "solar_mw")
MAX_DAYS = 400


def _issued(zone: str) -> dict[str, dict]:
    """time -> {tech: MW} for the delivery-day hours of every kept issued run (a later run of the same hour wins)."""
    rows: dict[str, dict] = {}
    folder = DATA_DIR / "forecast" / "zones" / "history"
    for p in sorted(folder.glob("*T00Z.json")) if folder.is_dir() else []:
        z = (load_json(f"forecast/zones/history/{p.name}") or {}).get("zones", {}).get(zone)
        if not z:
            continue
        for i, (t, keep) in enumerate(zip(z["hourly"]["time"], z["in_delivery_day"], strict=True)):
            if keep:
                rows[pd.Timestamp(t).strftime("%Y-%m-%dT%H:%MZ")] = {k: z["hourly"][k][i] for k in TECHS if k in z["hourly"]}
    return rows


def handle(q: dict) -> tuple[int, dict]:
    zone = ALIASES.get(q.get("zone", "").strip().upper(), q.get("zone", "").strip().upper())
    if not ZONE.match(zone):
        return 400, {"error": "zone is required, e.g. zone=DE"}
    today = pd.Timestamp.now(tz="UTC").normalize()
    try:
        end = pd.Timestamp(q["to"], tz="UTC") if q.get("to") else today + pd.Timedelta(days=2)
        start = pd.Timestamp(q["from"], tz="UTC") if q.get("from") else end - pd.Timedelta(days=MAX_DAYS)
    except ValueError:
        return 400, {"error": "from and to must be YYYY-MM-DD"}
    if any(q.get(k) and not DATE.match(q[k]) for k in ("from", "to")) or start > end:
        return 400, {"error": "from and to must be YYYY-MM-DD, from before to"}
    if (end - start).days > MAX_DAYS:
        return 400, {"error": f"at most {MAX_DAYS} days per call"}
    hind = load_json(f"forecast/zones/hindcast/{zone}.json")
    issued = _issued(zone)
    if not hind and not issued:
        return 404, {"error": f"no history for zone {zone}"}
    rows: dict[str, tuple[str, dict]] = {}
    if hind:
        h = hind["hourly"]
        for i, t in enumerate(h["time"]):
            rows[t] = ("hindcast", {k: h[k][i] for k in TECHS if k in h})
    for t, v in issued.items():
        rows[t] = ("issued", v)
    lo, hi = start.strftime("%Y-%m-%dT%H:%MZ"), (end + pd.Timedelta(days=1)).strftime("%Y-%m-%dT%H:%MZ")
    times = sorted(t for t in rows if lo <= t < hi)
    techs = [k for k in TECHS if any(k in rows[t][1] for t in times)]
    hourly = {"time": times, "kind": [rows[t][0] for t in times]}
    for k in techs:
        hourly[k] = [rows[t][1].get(k) for t in times]
    return 200, {"contract": "zone-forecast/v1", "view": "history", "zone": zone,
                 "hindcast_model_version": (hind or {}).get("model_version"),
                 "hindcast_method": (hind or {}).get("method"),
                 "hindcast_from": (hind or {}).get("from"), "first_issued": min(issued) if issued else None,
                 "note": "hindcast = walk-forward backtest (no hindsight weather, fitted on earlier months only); "
                         "issued = as published. Hours are UTC starts; MW is the hour's mean.",
                 "hourly": hourly}


class handler(BaseHTTPRequestHandler):  # noqa: N801
    def do_GET(self):  # noqa: N802
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        status, body = handle(q)
        send(self, status, body, cache=900)
