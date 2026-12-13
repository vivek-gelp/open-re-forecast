"""Fetch one past ECMWF open-data run (IFS or AIFS, 00Z) from the AWS open-data bucket.

The bucket holds the same files as data.ecmwf.int, kept after the live window ends. Each
step file is global (about 120 MB); its .index lists byte ranges per field, so only the
fields we need (100 m wind and ssrd) are downloaded, about 4 MB a step.

Fields are cropped to ARCHIVE_BOX, sampled every STRIDE cells (0.5 deg) and turned into
the same quantities as the live grids (layers/weather_grid): 100 m wind speed at each
step and GHI as the mean over the interval ending at each step.
"""
from __future__ import annotations

import json
import tempfile
import time
from pathlib import Path

import numpy as np
import requests

from data.sources._grib import crop, open_fields

BUCKET = "https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com"
MODEL_PATH = {"ifs": "ifs", "aifs": "aifs-single"}
# Steps up to 48 h of the 00Z run cover the next local (CET/CEST) day, which is what is
# forecast before the noon day-ahead gate; the first step is only used to de-accumulate ssrd.
# IFS open data is 3-hourly, AIFS 6-hourly (AIFS is on the bucket from about March 2025).
MODEL_STEPS = {"ifs": list(range(21, 49, 3)), "aifs": list(range(18, 49, 6))}
STEPS = MODEL_STEPS["ifs"]
PARAMS = ("100u", "100v", "ssrd")
ARCHIVE_BOX = (41.0, 61.0, -5.0, 25.0)  # lat_min, lat_max, lon_min, lon_max: every zone in layers/zones
STRIDE = 2  # 0.25 deg grid sampled every second cell -> 0.5 deg
UA = {"User-Agent": "open-re-forecast/1.0 (research archive fetch)"}


class MissingRun(Exception):
    pass


def _key(day: str, step: int, model: str, ext: str) -> str:
    d = day.replace("-", "")
    return f"{d}/00z/{MODEL_PATH[model]}/0p25/oper/{d}000000-{step}h-oper-fc.{ext}"


def _get(url: str, headers: dict | None = None, tries: int = 6) -> bytes:
    for attempt in range(tries):
        try:
            r = requests.get(url, headers={**UA, **(headers or {})}, timeout=60)
            if r.status_code in (403, 404):
                raise MissingRun(f"{r.status_code} {url}")
            r.raise_for_status()
            return r.content
        except MissingRun:
            raise
        except requests.RequestException:
            if attempt == tries - 1:
                raise
            time.sleep(5 * 2 ** attempt)  # S3 answers 503 SlowDown under load: back off 5, 10, 20, 40, 80 s
    raise RuntimeError("unreachable")


def fetch_step(day: str, step: int, model: str = "ifs") -> bytes:
    """The GRIB messages for PARAMS at one step, concatenated (byte ranges from the .index)."""
    index = [json.loads(line) for line in _get(f"{BUCKET}/{_key(day, step, model, 'index')}").decode().splitlines() if line]
    parts = [e for e in index if e.get("param") in PARAMS]
    found = {e["param"] for e in parts}
    if found != set(PARAMS):
        raise MissingRun(f"{day} step {step}: params {sorted(found)} in index")
    url = f"{BUCKET}/{_key(day, step, model, 'grib2')}"
    return b"".join(_get(url, {"Range": f"bytes={e['_offset']}-{e['_offset'] + e['_length'] - 1}"}) for e in parts)


def parse_day(step_bytes: dict[int, bytes], box=ARCHIVE_BOX, stride: int = STRIDE) -> dict:
    """{step: grib bytes} -> lat, lon, ws100 [step, lat, lon], ghi_wm2 [step, lat, lon] (interval mean ending at step)."""
    ws, acc, lat, lon = [], [], None, None
    steps = sorted(step_bytes)
    with tempfile.TemporaryDirectory() as tmp:
        for s in steps:
            p = Path(tmp) / f"s{s}.grib2"
            p.write_bytes(step_bytes[s])
            ds = crop(open_fields(p), box, stride)
            lat, lon = ds.latitude.values.astype("float32"), ds.longitude.values.astype("float32")
            ws.append(np.hypot(ds["u100"].values.squeeze(), ds["v100"].values.squeeze()).astype("float32"))
            acc.append(ds["ssrd"].values.squeeze().astype("float64"))
    ghi = np.full((len(steps),) + ws[0].shape, np.nan, dtype="float32")
    for i in range(1, len(steps)):
        ghi[i] = np.clip((acc[i] - acc[i - 1]) / ((steps[i] - steps[i - 1]) * 3600), 0, None)
    return {"steps": np.array(steps), "lat": lat, "lon": lon, "ws100": np.stack(ws), "ghi_wm2": ghi}


def fetch_day(day: str, model: str = "ifs") -> dict:
    """One 00Z run, steps MODEL_STEPS[model], cropped and parsed. Raises MissingRun if the bucket lacks it."""
    return parse_day({s: fetch_step(day, s, model) for s in MODEL_STEPS[model]})
