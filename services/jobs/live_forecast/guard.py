"""Decide whether a scheduled live run has work to do (GitHub fires crons late or not at all, so several are set).

    python -m services.jobs.live_forecast.guard --latest <live-data forecast/latest.json or missing>

Prints `run` or `skip` and writes `go=true|false` to $GITHUB_OUTPUT. Work exists when the newest
ECMWF run we use (00Z from about 07:35 UTC, 12Z from about 19:35 UTC) is published on the open-data
bucket and our latest forecast was not made from it yet.
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import requests

BUCKET = "https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com"
READY_AFTER = {0: pd.Timedelta(hours=7, minutes=35), 12: pd.Timedelta(hours=19, minutes=35)}


def expected_run(now: pd.Timestamp) -> pd.Timestamp:
    day = now.normalize()
    if now >= day + READY_AFTER[12]:
        return day + pd.Timedelta(hours=12)
    if now >= day + READY_AFTER[0]:
        return day
    return day - pd.Timedelta(hours=12)


def published(run: pd.Timestamp, get=requests.head) -> bool:
    key = f"{run:%Y%m%d}/{run:%H}z/ifs/0p25/oper/{run:%Y%m%d%H}0000-78h-oper-fc.index"
    try:
        return get(f"{BUCKET}/{key}", timeout=20).status_code == 200
    except requests.RequestException:
        return True  # cannot tell: let the job try (it waits for the run itself)


def decide(latest: dict | None, now: pd.Timestamp, get=requests.head) -> tuple[bool, str]:
    want = expected_run(now)
    done = (latest or {}).get("models", {}).get("ifs", {}).get("run")
    if done and pd.Timestamp(done) >= want:
        return False, f"forecast from {done} already made"
    if not published(want, get):
        return False, f"ECMWF {want:%Y-%m-%d %H}Z not published yet"
    return True, f"new run {want:%Y-%m-%d %H}Z (last forecast from {done})"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--latest", default="")
    a = ap.parse_args(argv)
    p = Path(a.latest) if a.latest else None
    latest = json.loads(p.read_text()) if p and p.exists() and p.stat().st_size else None
    go, why = decide(latest, pd.Timestamp(datetime.now(UTC)))
    print(("run: " if go else "skip: ") + why)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"go={'true' if go else 'false'}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
