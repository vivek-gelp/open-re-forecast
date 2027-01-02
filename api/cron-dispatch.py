"""GET /api/cron-dispatch  Vercel cron: start the `live` GitHub workflow (GitHub's own crons fire late or not at all).

Vercel calls this on the schedule in vercel.json with `Authorization: Bearer $CRON_SECRET`. It needs two
environment settings on the Vercel project (never in the repo):
  CRON_SECRET          any long random string (Vercel adds it to the cron call)
  GH_DISPATCH_TOKEN    a fine-grained GitHub token for vivek-gelp/open-re-forecast only, permission Actions: read and write
Without them it answers 503 and does nothing. The workflow's guard step skips the run if there is no new ECMWF run.
"""
from __future__ import annotations

import hmac
import json
import os
import sys
import urllib.request
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # Vercel does not put api/ on sys.path
from _common import send  # noqa: E402, I001

REPO = "vivek-gelp/open-re-forecast"
WORKFLOW = "live.yml"


def dispatch(token: str, opener=urllib.request.urlopen) -> int:
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/actions/workflows/{WORKFLOW}/dispatches",
        data=json.dumps({"ref": "main", "inputs": {"force": "false"}}).encode(), method="POST",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "open-re-forecast-cron"})
    with opener(req, timeout=20) as r:
        return r.status


def handle(auth: str | None, env=os.environ, opener=urllib.request.urlopen) -> tuple[int, dict]:
    secret, token = env.get("CRON_SECRET"), env.get("GH_DISPATCH_TOKEN")
    if not secret or not token:
        return 503, {"error": "cron dispatch not configured (CRON_SECRET and GH_DISPATCH_TOKEN)"}
    if not hmac.compare_digest((auth or "").encode(), f"Bearer {secret}".encode()):
        return 401, {"error": "unauthorised"}
    try:
        status = dispatch(token, opener)
    except Exception:  # noqa: BLE001 - never echo the token or the GitHub error body
        return 502, {"error": "GitHub dispatch failed"}
    return (200, {"dispatched": WORKFLOW}) if status == 204 else (502, {"error": f"GitHub answered {status}"})


class handler(BaseHTTPRequestHandler):  # noqa: N801
    def do_GET(self):  # noqa: N802
        status, body = handle(self.headers.get("Authorization"))
        send(self, status, body, cache=0)
