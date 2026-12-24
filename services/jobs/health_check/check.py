"""Fail loudly when the public site is stale or broken.

    python -m services.jobs.health_check.check --base https://open-re-forecast.vercel.app
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime

import requests

MAX_AGE_H = 18  # live job runs twice a day, but GitHub often starts its crons hours late
MAX_SCORES_AGE_H = 30  # truth job runs daily; a missed cron run is caught the next day
# Zone forecast comes from the 00Z run. GitHub often starts the morning live job around 15:00-16:00 UTC,
# so until it lands the newest zone forecast is yesterday's 00Z run, up to about 40 h old.
MAX_ZONE_RUN_AGE_H = 42


def evaluate(latest: dict, now: datetime) -> list[str]:
    """Problems with a state-forecast/v1 document; empty list means healthy."""
    problems = []
    try:
        issued = datetime.fromisoformat(latest["issue_time"])
    except (KeyError, ValueError):
        return ["latest.json has no valid issue_time"]
    age_h = (now - issued).total_seconds() / 3600
    if age_h > MAX_AGE_H:
        problems.append(f"forecast is {age_h:.1f} h old (limit {MAX_AGE_H} h)")
    if not latest.get("models"):
        problems.append("no weather model contributed")
    for st in ("IN-RJ", "IN-GJ", "IN-TN"):
        if st not in latest.get("states", {}):
            problems.append(f"state {st} missing")
    return problems


def evaluate_scores(doc: dict, now: datetime) -> list[str]:
    try:
        made = datetime.fromisoformat(doc["generated_at"])
    except (KeyError, ValueError):
        return ["scores have no valid generated_at"]
    age_h = (now - made).total_seconds() / 3600
    return [f"scores are {age_h:.1f} h old (limit {MAX_SCORES_AGE_H} h): did the truth job run?"] if age_h > MAX_SCORES_AGE_H else []


def evaluate_zones(doc: dict, now: datetime) -> list[str]:
    try:
        run = datetime.fromisoformat(doc["run"])
    except (KeyError, ValueError):
        return ["zone forecast has no valid run"]
    age_h = (now - run).total_seconds() / 3600
    problems = [f"zone forecast is from a run {age_h:.1f} h old (limit {MAX_ZONE_RUN_AGE_H} h)"] if age_h > MAX_ZONE_RUN_AGE_H else []
    if "DE" not in doc.get("zones", {}):
        problems.append("zone DE missing from the zone forecast")
    return problems


MCP_INIT = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "health-check", "version": "1"}}}


def check(base: str, now: datetime | None = None, get=requests.get, post=requests.post) -> list[str]:
    now = now or datetime.now(UTC)
    problems = []
    r = get(f"{base}/data/forecast/latest.json", timeout=30)
    if r.status_code != 200:
        return [f"latest.json HTTP {r.status_code}"]
    problems += evaluate(r.json(), now)
    sc = get(f"{base}/v1/scores", timeout=30)
    problems += evaluate_scores(sc.json(), now) if sc.status_code == 200 else [f"/v1/scores HTTP {sc.status_code}"]
    z = get(f"{base}/v1/zone-forecast?zone=DE", timeout=30)
    problems += evaluate_zones(z.json(), now) if z.status_code == 200 else [f"/v1/zone-forecast HTTP {z.status_code}"]
    for path in ("/v1/weather/point?lat=27.5&lon=71.9", "/v1/weather/point?lat=52.5&lon=13.4", "/v1/forecast?state=IN-RJ"):
        w = get(f"{base}{path}", timeout=60)
        if w.status_code != 200:
            problems.append(f"{path.split('?')[0]} ({path.split('?')[1]}) HTTP {w.status_code}")
    m = post(f"{base}/mcp", json=MCP_INIT, headers={"Accept": "application/json, text/event-stream"}, timeout=30)
    if m.status_code != 200 or "result" not in (m.json() or {}):
        problems.append(f"/mcp initialize HTTP {m.status_code}")
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://open-re-forecast.vercel.app")
    problems = check(ap.parse_args().base)
    print(json.dumps({"ok": not problems, "problems": problems}, indent=2))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
