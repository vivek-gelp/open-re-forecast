"""Fail loudly when the public site is stale or broken.

    python -m services.jobs.health_check.check --base https://open-re-forecast.vercel.app
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime

import requests

MAX_AGE_H = 14  # live job runs every 12 h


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


def check(base: str, now: datetime | None = None, get=requests.get) -> list[str]:
    now = now or datetime.now(UTC)
    problems = []
    r = get(f"{base}/data/forecast/latest.json", timeout=30)
    if r.status_code != 200:
        return [f"latest.json HTTP {r.status_code}"]
    problems += evaluate(r.json(), now)
    w = get(f"{base}/v1/weather/point?lat=27.5&lon=71.9", timeout=60)
    if w.status_code != 200:
        problems.append(f"/v1/weather/point HTTP {w.status_code}")
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="https://open-re-forecast.vercel.app")
    problems = check(ap.parse_args().base)
    print(json.dumps({"ok": not problems, "problems": problems}, indent=2))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
