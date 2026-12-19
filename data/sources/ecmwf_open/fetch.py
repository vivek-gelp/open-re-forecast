"""Fetch the latest ECMWF open-data run and turn it into point time series.

ssrd is accumulated J/m2 since the run start: the mean GHI over the interval
(prev_step, step] is (ssrd[step] - ssrd[prev]) / seconds. Raw GRIB files are
kept untouched under raw/ecmwf_open/<model>/<run>/ with a manifest.
"""
from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from data.sources._grib import REGIONS, crop, open_fields, sample_points

MODELS = {"ifs": {"model": "ifs", "steps": list(range(0, 79, 3))},
          "aifs": {"model": "aifs-single", "steps": list(range(0, 79, 6))}}
PARAMS = ["ssrd", "100u", "100v", "2t"]


def parse_step_file(path, points, grid: dict | None = None, step: int | None = None) -> dict:
    """grid, if given, collects {region: {step: cropped dataset}} for every region in REGIONS (files are global)."""
    ds = open_fields(path)
    vals = sample_points(ds, points)
    if grid is not None:
        for region, bbox in REGIONS.items():
            grid.setdefault(region, {})[step] = crop(ds, bbox)
    step_h = float(pd.to_timedelta(ds["ssrd"].step.values).total_seconds() / 3600) if "step" in ds["ssrd"].coords else None
    return {"step_h": step_h, "values": vals}


def to_series(per_step: dict[int, dict], run: datetime, points) -> dict:
    out = {}
    steps = sorted(per_step)
    for p in points:
        rows, prev_s, prev_acc = [], None, None
        for s in steps:
            v = per_step[s][p]
            acc = v.get("ssrd")
            ghi = np.nan
            if prev_s is not None and acc is not None and prev_acc is not None:
                ghi = max(0.0, (acc - prev_acc) / ((s - prev_s) * 3600))
            ws = float(np.hypot(v.get("u100", np.nan), v.get("v100", np.nan)))
            interval = (s - prev_s) if prev_s is not None else np.nan
            rows.append({"valid_time": pd.Timestamp(run) + pd.Timedelta(hours=s), "interval_h": interval,
                         "ghi_wm2": ghi, "ws100": ws, "t2m_c": v.get("t2m", np.nan) - 273.15})
            prev_s, prev_acc = s, acc
        out[p] = pd.DataFrame(rows).set_index("valid_time")
    return out


def main_cycle(run: datetime) -> datetime:
    """The 00Z or 12Z run that a 06Z or 18Z run follows.

    The forecast and the European zone models are built on the 00Z and 12Z runs. GitHub often starts the
    morning cron hours late, after the shorter 06Z run is out, and `latest()` would then return 06Z: the zone
    forecast is skipped and the guard sees the day as done, so the zones go stale. The 00Z/12Z run is always
    published before the 06Z/18Z run that follows it.
    """
    return run - timedelta(hours=run.hour % 12, minutes=run.minute, seconds=run.second, microseconds=run.microsecond)


def fetch_point_series(key: str, points, raw_dir: Path, grid: dict | None = None) -> tuple[dict, datetime, str]:
    from ecmwf.opendata import Client

    cfg = MODELS[key]
    client = Client(source="ecmwf", model=cfg["model"], resol="0p25")
    run = client.latest(type="fc", step=cfg["steps"][-1], param=PARAMS)
    run = main_cycle(run.replace(tzinfo=UTC) if run.tzinfo is None else run)
    dest = Path(raw_dir) / "ecmwf_open" / key / run.strftime("%Y%m%dT%H")
    dest.mkdir(parents=True, exist_ok=True)
    per_step, manifest = {}, []
    for s in cfg["steps"]:
        target = dest / f"step{s:03d}.grib2"
        if not target.exists():
            client.retrieve(date=run.strftime("%Y%m%d"), time=run.hour, type="fc", step=s, param=PARAMS, target=str(target))
        manifest.append({"file": target.name, "bytes": target.stat().st_size, "fetched_at": datetime.now(UTC).isoformat()})
        per_step[s] = parse_step_file(target, points, grid, s)["values"]
    (dest / "manifest.json").write_text(json.dumps({"model": cfg["model"], "run": run.isoformat(), "source": "data.ecmwf.int",
                                                    "files": manifest}, indent=2))
    return to_series(per_step, run, points), run, f"ECMWF {cfg['model'].upper()} open data {run:%Y-%m-%d %HZ}"
