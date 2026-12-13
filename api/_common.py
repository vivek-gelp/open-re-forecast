"""Shared helpers for the site's Python functions (bundled into the site at deploy time)."""
from __future__ import annotations

import hmac
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
GRID_DIR = ROOT / "data" / "grids"
DATA_DIR = ROOT / "data"
# Same boxes as data/sources REGIONS (lat_min, lat_max, lon_min, lon_max); a test keeps them equal.
REGIONS = {"in": (6.0, 37.0, 68.0, 98.0), "eu": (34.0, 72.0, -12.0, 35.0)}
REGION_NAMES = {"in": "India", "eu": "Europe"}


def coverage() -> str:
    return "; ".join(f"{REGION_NAMES[r]} (lat {a:g} to {b:g}, lon {c:g} to {d:g})" for r, (a, b, c, d) in REGIONS.items())


def region_for(lat: float, lon: float) -> str | None:
    for r, (a, b, c, d) in REGIONS.items():
        if a <= lat <= b and c <= lon <= d:
            return r
    return None


def load_grids(region: str = "in") -> dict:
    from layers.weather_grid import load_grid

    return {p.stem: load_grid(p) for p in sorted((GRID_DIR / region).glob("*.npz"))}


def load_json(rel: str) -> dict | None:
    p = DATA_DIR / rel
    return json.loads(p.read_text()) if p.exists() else None


def authorized(headers) -> bool:
    tokens = {t.strip() for t in os.environ.get("PLANT_API_TOKENS", "").split(",") if t.strip()}
    auth = headers.get("Authorization", "")
    if not tokens or not auth.startswith("Bearer "):
        return False
    given = auth[7:].encode()
    return any(hmac.compare_digest(given, t.encode()) for t in tokens)


def send(h, status: int, body: dict, cache: int = 0):
    data = json.dumps(body, separators=(",", ":")).encode()
    h.send_response(status)
    h.send_header("Content-Type", "application/json")
    h.send_header("Access-Control-Allow-Origin", "*")
    # errors are never cached: a 503 before the first publish must not hide the data once it lands
    h.send_header("Cache-Control", f"public, max-age={cache}" if cache and 200 <= status < 300 else "no-store")
    h.end_headers()
    h.wfile.write(data)
