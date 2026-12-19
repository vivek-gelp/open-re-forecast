"""GET /v1/scores[?state=IN-RJ]  (contract scores/v1, public view; open, no token).
GET /v1/scores?zone=DE[,FR]  European zone forecast scores (contract zone-scores/v1; zone=all for every zone).

Serves the public accuracy file the truth job wrote (derived numbers only: error ratios and day counts;
CEA's daily figures are never served). Until a basis is published it holds no numbers at all.
"""
from __future__ import annotations

import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))  # Vercel does not put api/ on sys.path
from _common import load_json, send  # noqa: E402, I001


def _zones(q: dict) -> tuple[int, dict]:
    doc = load_json("scores/zones.json")
    if not doc:
        return 503, {"error": "no zone scores published yet (the first comes the day after the first zone forecast's delivery day)"}
    want = {z.strip().upper() for z in q["zone"].split(",") if z.strip()} - {"ALL"}
    want = {"DE" if z == "DE-LU" else z for z in want}
    if want:
        doc = {**doc, "summary": [r for r in doc.get("summary", []) if r["zone"] in want]}
    return 200, doc


def handle(q: dict) -> tuple[int, dict]:
    if q.get("zone"):
        return _zones(q)
    doc = load_json("scores/latest.json")
    if not doc:
        return 503, {"error": "no scores published yet"}
    want = {s.strip().upper() for s in q.get("state", "").split(",") if s.strip()}
    if want and (doc.get("scores") or {}).get("summary") is not None:
        doc = {**doc, "scores": {"summary": [r for r in doc["scores"]["summary"] if r["state_code"] in want]}}
    return 200, doc


class handler(BaseHTTPRequestHandler):  # noqa: N801
    def do_GET(self):  # noqa: N802
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        status, body = handle(q)
        send(self, status, body, cache=300)
