"""Fetch one past NOAA GFS 00Z run from the AWS Open Data bucket (noaa-gfs-bdp-pds, US public domain).

Same output as data/sources/ecmwf_archive.fetch_day (steps 21-48 every 3 h, 0.5 deg over
ARCHIVE_BOX, 100 m wind speed at each step, GHI as the mean over the 3 h ending at the step), so
the zone models treat GFS like the ECMWF models. Only the byte ranges of DSWRF (surface), UGRD and
VGRD (100 m) are read, using each file's .idx.

GFS DSWRF is an average since the last 6-hour boundary h0 = 6*floor((f-1)/6). The mean over
(p, f] with p = f - 3 is avg(f) when p == h0, else (avg(f)*(f-h0) - avg(p)*(p-h0)) / (f-p).
"""
from __future__ import annotations

import tempfile
import time
from pathlib import Path

import numpy as np
import requests

from data.sources._grib import crop, open_fields

BUCKET = "https://noaa-gfs-bdp-pds.s3.amazonaws.com"
STEPS = list(range(21, 49, 3))
WANT = {("DSWRF", "surface"), ("UGRD", "100 m above ground"), ("VGRD", "100 m above ground")}
ARCHIVE_BOX = (41.0, 61.0, -5.0, 25.0)  # same as data/sources/ecmwf_archive
STRIDE = 2
UA = {"User-Agent": "open-re-forecast/1.0 (research archive fetch)"}


class MissingRun(Exception):
    pass


def _key(day: str, step: int, ext: str = "") -> str:
    d = day.replace("-", "")
    return f"gfs.{d}/00/atmos/gfs.t00z.pgrb2.0p25.f{step:03d}{ext}"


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


def parse_idx(text: str) -> list[tuple[int, int | None, str, str]]:
    """GFS .idx lines 'n:offset:d=..:VAR:LEVEL:desc:' -> (offset, end or None, var, level) for the fields we want."""
    rows = [line.split(":") for line in text.splitlines() if line.strip()]
    out = []
    for i, r in enumerate(rows):
        if (r[3], r[4]) in WANT:
            end = int(rows[i + 1][1]) - 1 if i + 1 < len(rows) else None
            out.append((int(r[1]), end, r[3], r[4]))
    return out


def fetch_step(day: str, step: int) -> bytes:
    parts = parse_idx(_get(f"{BUCKET}/{_key(day, step, '.idx')}").decode())
    if {(v, lv) for _, _, v, lv in parts} != WANT:
        raise MissingRun(f"{day} f{step:03d}: fields {sorted({p[2] for p in parts})} in idx")
    url = f"{BUCKET}/{_key(day, step)}"
    return b"".join(_get(url, {"Range": f"bytes={a}-{b if b is not None else ''}"}) for a, b, _, _ in parts)


def deaverage(steps: list[int], avg: list[np.ndarray]) -> np.ndarray:
    """Per-step running averages since the last 6 h boundary -> mean over the 3 h ending at each step (first is NaN)."""
    out = np.full((len(steps),) + avg[0].shape, np.nan, dtype="float32")
    pos = {s: i for i, s in enumerate(steps)}
    for i, f in enumerate(steps):
        p = f - 3
        h0 = 6 * ((f - 1) // 6)
        if p == h0:
            out[i] = avg[i]
        elif p in pos:
            out[i] = (avg[i] * (f - h0) - avg[pos[p]] * (p - h0)) / (f - p)
    return np.clip(out, 0, None)


def fetch_day(day: str, model: str = "gfs") -> dict:
    """One 00Z run, steps 21-48, cropped and parsed. Raises MissingRun if the bucket lacks it."""
    ws, avg, lat, lon = [], [], None, None
    with tempfile.TemporaryDirectory() as tmp:
        for s in STEPS:
            p = Path(tmp) / f"f{s}.grib2"
            p.write_bytes(fetch_step(day, s))
            ds = crop(open_fields(p), ARCHIVE_BOX, STRIDE)
            lat, lon = ds.latitude.values.astype("float32"), ds.longitude.values.astype("float32")
            ws.append(np.hypot(ds["u100"].values.squeeze(), ds["v100"].values.squeeze()).astype("float32"))
            avg.append(ds["sdswrf"].values.squeeze().astype("float64"))
    return {"steps": np.array(STEPS), "lat": lat, "lon": lon, "ws100": np.stack(ws), "ghi_wm2": deaverage(STEPS, avg)}
