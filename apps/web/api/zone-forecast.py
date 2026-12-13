"""GET /v1/zone-forecast[?zone=DE][&all_hours=1][&run=YYYY-MM-DD]  (also /v1/forecast?zone=...; zone-forecast/v1; open).

Hourly wind (onshore, offshore) and solar MW for European zones for the next local day (the day-ahead auction
day), issued from the ECMWF 00Z run about 08:00 UTC. Reads data/forecast/zones.json written by the live job.
By default only the delivery day's hours are returned; all_hours=1 returns every hour the run covers.
run=YYYY-MM-DD returns that day's 00Z forecast exactly as it was issued (the last 90 runs are kept);
runs=1 lists the run dates available. Past forecasts are never recomputed, so they can be scored honestly.
"""
from __future__ import annotations

import re
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))  # Vercel does not put api/ on sys.path
from _common import DATA_DIR, load_json, send  # noqa: E402, I001

HEAD = ("contract", "model_version", "issue_time", "run", "models", "models_left_out", "models_trained", "partial_blend",
        "source", "licence", "attribution", "method", "zones_failed")
ALIASES = {"DE-LU": "DE", "DK1": "DK", "DK2": "DK"}


HISTORY = "forecast/zones/history"
RUN_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _runs() -> list[str]:
    folder = DATA_DIR / HISTORY
    names = sorted(p.stem for p in folder.glob("*T00Z.json")) if folder.is_dir() else []
    return [f"{n[:4]}-{n[4:6]}-{n[6:8]}" for n in names]


def handle(q: dict) -> tuple[int, dict]:
    if q.get("runs", "0").lower() in ("1", "true", "yes"):
        return 200, {"contract": "zone-forecast/v1", "runs": _runs()}
    run = q.get("run", "").strip()
    if run:
        if not RUN_DATE.match(run):
            return 400, {"error": "run must be YYYY-MM-DD (the date of the 00Z run)"}
        doc = load_json(f"{HISTORY}/{run.replace('-', '')}T00Z.json")
        if not doc:
            have = _runs()
            return 404, {"error": f"no kept forecast for run {run}", "first_run": have[0] if have else None,
                         "last_run": have[-1] if have else None}
    else:
        doc = load_json("forecast/zones.json")
    if not doc:
        return 503, {"error": "no zone forecast published yet"}
    zones = doc.get("zones", {})
    asked = [s.strip().upper() for s in q.get("zone", "").split(",") if s.strip() and s.strip().lower() != "all"]
    want = [ALIASES.get(z, z) for z in asked] or sorted(zones)
    unknown = [z for z in want if z not in zones]
    if unknown:
        return 404, {"error": f"unknown zone {unknown}; have {sorted(zones)}"}
    all_hours = q.get("all_hours", "0").lower() in ("1", "true", "yes")
    out = {k: doc[k] for k in HEAD if k in doc}
    out["zones"] = {}
    for code in want:
        z = zones[code]
        keep = [True] * len(z["in_delivery_day"]) if all_hours else z["in_delivery_day"]
        hourly = {k: [v for v, k2 in zip(vals, keep, strict=True) if k2] for k, vals in z["hourly"].items()}
        out["zones"][code] = {k: v for k, v in z.items() if k not in ("hourly", "in_delivery_day")} | {"hourly": hourly}
        if all_hours:
            out["zones"][code]["in_delivery_day"] = z["in_delivery_day"]
    return 200, out


class handler(BaseHTTPRequestHandler):  # noqa: N801
    def do_GET(self):  # noqa: N802
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        status, body = handle(q)
        send(self, status, body, cache=300)
