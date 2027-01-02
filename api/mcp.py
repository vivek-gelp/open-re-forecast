"""POST /mcp  Model Context Protocol server (Streamable HTTP, stateless, JSON responses; open, no token).

Tools read the same batch outputs as the REST API: state forecasts, accuracy scores and the weather grids.
Each tool calls the matching REST handler, so both always return the same numbers.
"""
from __future__ import annotations

import importlib.util
import json
import logging
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # Vercel does not put api/ on sys.path
from _common import coverage  # noqa: E402, I001

HERE = Path(__file__).resolve().parent
VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
SERVER = {"name": "open-re-forecast", "title": "Open RE Forecast", "version": "1.0.0"}
INSTRUCTIONS = ("Open day-ahead solar, wind and demand forecasts for Indian states (Rajasthan IN-RJ, Gujarat IN-GJ, "
                "Tamil Nadu IN-TN), their public daily accuracy, hourly wind and solar MW for European zones, and blended "
                "weather (ECMWF IFS, AIFS, NOAA GFS) for "
                f"{coverage()}. Energy in GWh (1 GWh = 1 MU), power in MW. Cite the attribution field.")


def _rest(name: str):
    spec = importlib.util.spec_from_file_location(f"rest_{name.replace('-', '_')}", HERE / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.handle


TOOLS = [
    {"name": "get_state_forecast",
     "description": "Day-ahead and D+2 forecast for Indian states: daily solar, wind and demand energy (GWh), peaks, "
                    "residual load and evening gap. Set blocks=true for 15-minute MW blocks with p10/p50/p90.",
     "inputSchema": {"type": "object", "properties": {
         "state": {"type": "string", "description": "IN-RJ, IN-GJ or IN-TN; comma-separated for several; omit for all"},
         "date": {"type": "string", "description": "YYYY-MM-DD (IST day); omit for every forecast day"},
         "blocks": {"type": "boolean", "description": "include 15-minute blocks (large)"}}},
     "rest": "forecast"},
    {"name": "get_zone_forecast",
     "description": "Hourly wind (onshore, offshore) and solar generation forecast in MW for European zones (DE, FR, NL, BE, AT, "
                    "CH, CZ, PL, HU, SI, DK) for the next local day: a blend of ECMWF IFS, ECMWF AIFS and NOAA GFS 00Z runs, "
                    "issued around 08:00 UTC, before the day-ahead gate. Includes installed capacity and the backtest error. "
                    "With run, a past forecast exactly as it was issued.",
     "inputSchema": {"type": "object", "properties": {
         "zone": {"type": "string", "description": "zone code, e.g. DE (DE-LU accepted); comma-separated; omit for all"},
         "all_hours": {"type": "boolean", "description": "every hour the run covers, not only the delivery day"},
         "run": {"type": "string", "description": "YYYY-MM-DD of a past 00Z run (last 90 kept); omit for the latest"}}},
     "rest": "zone-forecast"},
    {"name": "get_accuracy",
     "description": "Public daily accuracy of the live forecast against official actuals: normalised mean absolute "
                    "error and skill versus persistence, per state and horizon, with the day count. With zone, the European "
                    "zone forecasts' rolling error and skill versus persistence and the TSOs' own forecast.",
     "inputSchema": {"type": "object", "properties": {
         "state": {"type": "string", "description": "IN-RJ, IN-GJ or IN-TN; omit for all"},
         "zone": {"type": "string", "description": "European zone code(s), e.g. DE, or all; replaces state"}}},
     "rest": "scores"},
    {"name": "get_weather_point",
     "description": "Weather forecast series at a point from each model: GHI (W/m2, mean over the interval ending at "
                    f"valid_time), 100 m wind speed (m/s) and 2 m temperature (C). Coverage: {coverage()}.",
     "inputSchema": {"type": "object", "required": ["lat", "lon"], "properties": {
         "lat": {"type": "number"}, "lon": {"type": "number"},
         "start": {"type": "string", "description": "ISO time or YYYY-MM-DD"},
         "end": {"type": "string", "description": "ISO time or YYYY-MM-DD (whole day included)"}}},
     "rest": "weather"},
    {"name": "get_weather_grid",
     "description": "Weather field over a box at one valid time from one model (ifs, aifs or gfs). "
                    f"Coverage: {coverage()}. At most 40,000 cells.",
     "inputSchema": {"type": "object", "required": ["valid_time", "bbox"], "properties": {
         "valid_time": {"type": "string", "description": "ISO 8601"},
         "bbox": {"type": "string", "description": "minlon,minlat,maxlon,maxlat"},
         "vars": {"type": "string", "description": "comma list of ghi, t2m, ws100"},
         "model": {"type": "string", "enum": ["ifs", "aifs", "gfs"]}}},
     "rest": "weather-grid"},
]
BY_NAME = {t["name"]: t for t in TOOLS}
MAX_BODY = 64 * 1024   # bytes per POST (same cap as the globe's /mcp)
MAX_BATCH = 20         # JSON-RPC messages per batch
log = logging.getLogger("mcp")


def _q(args: dict) -> dict:
    return {k: (("1" if v else "0") if isinstance(v, bool) else str(v)) for k, v in (args or {}).items() if v is not None}


def call_tool(name: str, args: dict) -> dict:
    tool = BY_NAME[name]
    status, body = _rest(tool["rest"])(_q(args))
    text = json.dumps(body, separators=(",", ":"))
    out = {"content": [{"type": "text", "text": text}], "isError": status != 200}
    if status == 200:
        out["structuredContent"] = body
    return out


def rpc(msg: dict) -> dict | None:
    """One JSON-RPC message in, one response out (None for a notification)."""
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params")
    if mid is None:
        return None  # notifications (initialized, cancelled) need no answer

    def ok(result):
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def err(code, text):
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": text}}

    if params is None:
        params = {}
    if not isinstance(params, dict):
        return err(-32602, "params must be an object")
    if method == "initialize":
        asked = params.get("protocolVersion")
        return ok({"protocolVersion": asked if asked in VERSIONS else VERSIONS[0], "capabilities": {"tools": {"listChanged": False}},
                   "serverInfo": SERVER, "instructions": INSTRUCTIONS})
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": [{k: v for k, v in t.items() if k != "rest"} for t in TOOLS]})
    if method == "tools/call":
        name = params.get("name")
        if name not in BY_NAME:
            return err(-32602, f"unknown tool {name!r}")
        args = params.get("arguments") or {}
        if not isinstance(args, dict):
            return err(-32602, "arguments must be an object")
        try:
            return ok(call_tool(name, args))
        except Exception:  # noqa: BLE001 - report as a tool error, never a crash; detail goes to the log only
            log.exception("tool %s failed", name)
            return ok({"content": [{"type": "text", "text": "tool failed; try again later"}], "isError": True})
    return err(-32601, f"method not found: {method}")


def _fail(status: int, text: str) -> tuple[int, dict]:
    return status, {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": text}}


def handle_body(raw: bytes) -> tuple[int, dict | list | None]:
    if len(raw) > MAX_BODY:
        return _fail(413, f"request over {MAX_BODY} bytes")
    try:
        msg = json.loads(raw or b"null")
    except ValueError:
        return 400, {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
    if isinstance(msg, list):
        if len(msg) > MAX_BATCH:
            return _fail(400, f"batch over {MAX_BATCH} messages")
        out = [r for r in (rpc(m) for m in msg if isinstance(m, dict)) if r is not None]
        return (200, out) if out else (202, None)
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
        return _fail(400, "invalid request")
    r = rpc(msg)
    return (200, r) if r is not None else (202, None)


class handler(BaseHTTPRequestHandler):  # noqa: N801
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Accept, Mcp-Session-Id, Mcp-Protocol-Version")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")

    def do_OPTIONS(self):  # noqa: N802
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self):  # noqa: N802 - no server-initiated stream in a stateless server
        self.send_response(405)
        self._cors()
        self.send_header("Allow", "POST")
        self.end_headers()

    do_DELETE = do_GET  # noqa: N815 - no sessions to end

    def do_POST(self):  # noqa: N802
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = -1
        if n > MAX_BODY:
            status, body = _fail(413, f"request over {MAX_BODY} bytes")  # refuse before reading
        elif n < 0:
            status, body = _fail(400, "bad Content-Length")
        else:
            status, body = handle_body(self.rfile.read(n) if n else b"")
        self.send_response(status)
        self._cors()
        if body is None:
            self.end_headers()
            return
        data = json.dumps(body, separators=(",", ":")).encode()
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)
