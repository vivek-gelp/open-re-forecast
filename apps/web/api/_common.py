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


def load_grids() -> dict:
    from layers.weather_grid import load_grid

    return {p.stem: load_grid(p) for p in sorted(GRID_DIR.glob("*.npz"))}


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
    h.send_header("Cache-Control", f"public, max-age={cache}" if cache else "no-store")
    h.end_headers()
    h.wfile.write(data)
