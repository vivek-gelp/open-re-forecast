"""Fetch the latest GFS run for India from the NOMADS grib filter.

GFS hourly files carry DSWRF as an average since the last 6-hour boundary.
The mean over hour (h-1, h] is A_h*(h-h0) - A_{h-1}*(h-1-h0), h0 = 6*floor((h-1)/6).
"""
from __future__ import annotations

import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from data.sources._grib import REGIONS, crop, open_fields, sample_points

BASE = "https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p25_1hr.pl"
STEPS = list(range(0, 79))
BBOX = {"toplat": 38, "leftlon": 66, "rightlon": 98, "bottomlat": 5}


def _bbox(region: str) -> dict:
    la0, la1, lo0, lo1 = REGIONS[region]
    return BBOX if region == "in" else {"toplat": la1 + 1, "leftlon": lo0 - 1, "rightlon": lo1 + 1, "bottomlat": la0 - 1}


def _url(run: datetime, step: int, region: str = "in") -> str:
    ymd, hh = run.strftime("%Y%m%d"), run.strftime("%H")
    q = (f"dir=%2Fgfs.{ymd}%2F{hh}%2Fatmos&file=gfs.t{hh}z.pgrb2.0p25.f{step:03d}"
         "&var_DSWRF=on&var_TMP=on&var_UGRD=on&var_VGRD=on&lev_surface=on&lev_2_m_above_ground=on"
         "&lev_100_m_above_ground=on&subregion=" + "".join(f"&{k}={v}" for k, v in _bbox(region).items()))
    return f"{BASE}?{q}"


def latest_run(now: datetime | None = None) -> datetime:
    now = now or datetime.now(UTC)
    t = now.replace(minute=0, second=0, microsecond=0)
    t = t.replace(hour=(t.hour // 6) * 6)
    for i in range(0, 5):
        run = t - timedelta(hours=6 * i)
        r = requests.get(_url(run, STEPS[-1]), timeout=60)
        if r.status_code == 200 and len(r.content) > 10_000:
            return run
    raise RuntimeError("No complete GFS run found in the last 24 h")


def parse_step_file(path, points, grid: dict | None = None, step: int | None = None, region: str = "in") -> dict:
    """grid, if given, collects {region: {step: cropped dataset}}; GFS files are fetched per region."""
    ds = open_fields(path)
    if grid is not None:
        grid.setdefault(region, {})[step] = crop(ds, REGIONS[region], stride=2)
    return sample_points(ds, points) if points else {}


def to_series(per_step: dict[int, dict], run: datetime, points) -> dict:
    out = {}
    for p in points:
        rows = []
        for h in sorted(per_step):
            v = per_step[h][p]
            ghi = np.nan
            if h >= 1 and h - 1 in per_step:
                h0 = 6 * ((h - 1) // 6)
                a_h = v.get("sdswrf", np.nan)
                a_prev = per_step[h - 1][p].get("sdswrf", np.nan) if h - 1 > h0 else 0.0
                ghi = max(0.0, a_h * (h - h0) - a_prev * (h - 1 - h0))
            rows.append({"valid_time": pd.Timestamp(run) + pd.Timedelta(hours=h), "interval_h": 1.0 if h else np.nan, "ghi_wm2": ghi,
                         "ws100": float(np.hypot(v.get("u100", np.nan), v.get("v100", np.nan))), "t2m_c": v.get("t2m", np.nan) - 273.15})
        out[p] = pd.DataFrame(rows).set_index("valid_time")
    return out


def _download(run: datetime, s: int, target: Path, region: str) -> None:
    for attempt in range(4):
        r = requests.get(_url(run, s, region), timeout=120)
        if r.status_code == 200:
            target.write_bytes(r.content)
            return
        time.sleep(5 * (attempt + 1))
    r.raise_for_status()


def fetch_region_grid(region: str, run: datetime, raw_dir: Path, grid: dict) -> None:
    """Grid-only fetch of one non-India region for weather/v1 (same run as the India fetch)."""
    dest = Path(raw_dir) / "gfs" / run.strftime("%Y%m%dT%H") / region
    dest.mkdir(parents=True, exist_ok=True)
    manifest = []
    for s in STEPS:
        target = dest / f"f{s:03d}.grib2"
        if not target.exists():
            _download(run, s, target, region)
        manifest.append({"file": target.name, "url": _url(run, s, region), "bytes": target.stat().st_size,
                         "fetched_at": datetime.now(UTC).isoformat()})
        parse_step_file(target, [], grid, s, region)
    (dest / "manifest.json").write_text(json.dumps({"run": run.isoformat(), "region": region, "files": manifest}, indent=2))


def fetch_point_series(points, raw_dir: Path, grid: dict | None = None) -> tuple[dict, datetime, str]:
    run = latest_run()
    dest = Path(raw_dir) / "gfs" / run.strftime("%Y%m%dT%H")
    dest.mkdir(parents=True, exist_ok=True)
    per_step, manifest = {}, []
    for s in STEPS:
        target = dest / f"f{s:03d}.grib2"
        if not target.exists():
            _download(run, s, target, "in")
        manifest.append({"file": target.name, "url": _url(run, s), "bytes": target.stat().st_size,
                         "fetched_at": datetime.now(UTC).isoformat()})
        per_step[s] = parse_step_file(target, points, grid, s)
    (dest / "manifest.json").write_text(json.dumps({"run": run.isoformat(), "files": manifest}, indent=2))
    return to_series(per_step, run, points), run, f"NOAA GFS 0.25 {run:%Y-%m-%d %HZ}"
