"""GET /v1/forecast[?state=IN-RJ][&date=YYYY-MM-DD][&blocks=1]  (contract state-forecast/v1; open, no token).
GET /v1/forecast?zone=DE[...] is the European zone forecast (same as /v1/zone-forecast).

Reads the newest batch forecast the live job wrote (data/forecast/latest.json); it never computes one.
Without state, every state is returned. Daily totals always; 15-minute blocks only with blocks=1.
"""
from __future__ import annotations

import importlib.util
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))  # Vercel does not put api/ on sys.path
from _common import load_json, send  # noqa: E402, I001

HEAD = ("contract", "model_version", "issue_time", "issue_time_ist", "models", "models_failed", "scored", "method",
        "attribution", "licence")


def _zones(q: dict) -> tuple[int, dict]:
    spec = importlib.util.spec_from_file_location("rest_zone_forecast", Path(__file__).resolve().parent / "zone-forecast.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.handle(q)


def handle(q: dict) -> tuple[int, dict]:
    if q.get("zone"):
        return _zones(q)
    doc = load_json("forecast/latest.json")
    if not doc:
        return 503, {"error": "no forecast published yet"}
    states = doc.get("states", {})
    want = [s.strip().upper() for s in q.get("state", "").split(",") if s.strip()] or sorted(states)
    unknown = [s for s in want if s not in states]
    if unknown:
        return 404, {"error": f"unknown state {unknown}; have {sorted(states)}"}
    date, blocks = q.get("date"), q.get("blocks", "0").lower() in ("1", "true", "yes")
    out = {k: doc[k] for k in HEAD if k in doc}
    out["states"] = {}
    for code in want:
        st = states[code]
        days = [d for d in st.get("days", []) if not date or d["date"] == date]
        if date and not days:
            return 404, {"error": f"{code} has no forecast for {date}; have {[d['date'] for d in st.get('days', [])]}"}
        entry = {k: st[k] for k in ("name", "country_code", "capacity") if k in st}
        entry["days"] = [{k: v for k, v in d.items() if k != "blocks"} for d in days]
        if blocks:
            entry["blocks"] = [b for b in st.get("blocks", []) if not date or str(b["start"]).startswith(date)]
        out["states"][code] = entry
    return 200, out


class handler(BaseHTTPRequestHandler):  # noqa: N801
    def do_GET(self):  # noqa: N802
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        status, body = handle(q)
        send(self, status, body, cache=300)
