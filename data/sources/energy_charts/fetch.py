"""Energy-Charts public API (api.energy-charts.info, Fraunhofer ISE; data CC BY 4.0 unless marked otherwise).

Used for training and scoring the zone wind and solar forecast (decision 0017). Raw JSON is
kept untouched with its URL and fetch time; parsers return hourly MW in UTC.

    /public_power?country=de&start=YYYY-MM-DD&end=YYYY-MM-DD      15-min net public generation by type, MW
    /installed_power?country=de&time_step=monthly                 installed capacity by type, GW
    /public_power_forecast?country=de&production_type=wind_onshore&forecast_type=day-ahead   TSO forecast, MW

The API rate-limits after about 30 quick calls (429): calls are 2 s apart, back off 20/60/120 s,
and a raw file already on disk is reused (closed quarters never change; the open quarter's file
name carries its end date).
"""
from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import requests

BASE = "https://api.energy-charts.info"
UA = {"User-Agent": "open-re-forecast/1.0 (wind and solar forecast scoring)"}
# our tech -> names Energy-Charts uses in public_power and installed_power
# Names in order of preference. Germany's installed_power splits solar into "Solar AC" (inverter rating) and
# "Solar DC" (module rating); generation is AC, so AC capacity is the right divisor.
TECHS = {"wind_onshore": ("Wind onshore",), "wind_offshore": ("Wind offshore",), "solar": ("Solar", "Solar AC", "Solar DC")}
TSO_TYPES = {"wind_onshore": "wind_onshore", "wind_offshore": "wind_offshore", "solar": "solar"}


class FetchError(Exception):
    pass


PAUSE_S = 2.0  # between calls, to stay under the rate limit


def _chunks(start: str, end: str, months: int = 3):
    """[start, end] in calendar quarters (each call stays small)."""
    s, e = pd.Timestamp(start), pd.Timestamp(end)
    m0 = s.replace(day=1)
    while m0 <= e:
        m1 = min(m0 + pd.DateOffset(months=months) - pd.Timedelta(days=1), e)
        yield max(m0, s), m1, m0
        m0 = m0 + pd.DateOffset(months=months)


def _get(path: str, params: dict, raw_dir: Path | None, name: str):
    url = f"{BASE}{path}"
    if raw_dir is not None and (raw_dir / f"{name}.json").exists():  # raw file already fetched (closed periods never change)
        return json.loads((raw_dir / f"{name}.json").read_text())
    time.sleep(PAUSE_S)
    for wait in (0, 20, 60, 120):
        time.sleep(wait)
        r = requests.get(url, params=params, headers=UA, timeout=120)
        if r.status_code == 429:
            continue
        if r.status_code == 404:
            return None  # "no content" for that country/type
        if r.status_code != 200:
            raise FetchError(f"{r.status_code} {r.url}")
        if raw_dir is not None:
            raw_dir.mkdir(parents=True, exist_ok=True)
            (raw_dir / f"{name}.json").write_bytes(r.content)
            (raw_dir / f"{name}.meta.json").write_text(json.dumps({"url": r.url, "fetched_at": datetime.now(UTC).isoformat()}))
        return r.json()
    raise FetchError(f"rate limited: {url} {params}")


def _hourly(ts_s, values) -> pd.Series:
    idx = pd.to_datetime(np.asarray(ts_s, dtype="int64"), unit="s", utc=True)
    s = pd.Series(np.asarray([np.nan if v is None else v for v in values], dtype="float64"), index=idx)
    return s.resample("1h").mean()


def parse_actuals(js: dict) -> pd.DataFrame:
    """public_power JSON -> hourly MW per tech (columns wind_onshore, wind_offshore, solar; missing types absent)."""
    if not js or "unix_seconds" not in js:
        raise FetchError("public_power: no unix_seconds")
    cols = {}
    for pt in js.get("production_types", []):
        for tech, names in TECHS.items():
            if pt.get("name") in names:
                cols[tech] = _hourly(js["unix_seconds"], pt["data"])
    return pd.DataFrame(cols)


def _month_start(t) -> pd.Timestamp:
    """installed_power time labels: "MM.YYYY" (monthly, e.g. Germany), "YYYY" (yearly) or an ISO date."""
    t = str(t).strip()
    if len(t) == 7 and t[2] == "." and t.replace(".", "").isdigit():
        return pd.Timestamp(year=int(t[3:]), month=int(t[:2]), day=1, tz="UTC")
    if len(t) == 4 and t.isdigit():
        return pd.Timestamp(year=int(t), month=1, day=1, tz="UTC")
    return pd.Timestamp(t, tz="UTC") if pd.Timestamp(t).tzinfo is None else pd.Timestamp(t).tz_convert("UTC")


def parse_installed(js: dict) -> pd.DataFrame:
    """installed_power JSON -> installed MW per tech, indexed by period start (UTC)."""
    if not js or "time" not in js:
        raise FetchError("installed_power: no time axis")
    idx = pd.DatetimeIndex([_month_start(t) for t in js["time"]])
    by_name = {pt.get("name"): pt["data"] for pt in js.get("production_types", [])}
    cols = {}
    for tech, names in TECHS.items():
        name = next((n for n in names if n in by_name), None)
        if name:
            cols[tech] = pd.Series([np.nan if v is None else 1000.0 * v for v in by_name[name]], index=idx)
    return pd.DataFrame(cols).sort_index()


def parse_tso_forecast(js: dict) -> pd.Series:
    if not js or "unix_seconds" not in js:
        return pd.Series(dtype="float64")
    vals = js.get("forecast_values") or js.get("data") or []
    return _hourly(js["unix_seconds"], vals)


def fetch_actuals(country: str, start: str, end: str, raw_dir: Path | None = None) -> pd.DataFrame:
    """Quarter by quarter (keeps each call small)."""
    frames = []
    for a, b, m0 in _chunks(start, end):
        js = _get("/public_power", {"country": country, "start": f"{a:%Y-%m-%d}", "end": f"{b:%Y-%m-%d}"},
                  raw_dir, f"public_power_{country}_{m0:%Y%m}_{b:%Y%m%d}")
        if js:
            frames.append(parse_actuals(js))
    if not frames:
        raise FetchError(f"no actuals for {country}")
    out = pd.concat(frames)
    return out[~out.index.duplicated(keep="last")].sort_index()


def fetch_installed(country: str, raw_dir: Path | None = None) -> pd.DataFrame:
    js = _get("/installed_power", {"country": country, "time_step": "monthly"}, raw_dir, f"installed_{country}")
    return parse_installed(js) if js else pd.DataFrame()


def fetch_tso_forecast(country: str, tech: str, start: str, end: str, raw_dir: Path | None = None) -> pd.Series:
    frames = []
    for a, b, m0 in _chunks(start, end):
        js = _get("/public_power_forecast", {"country": country, "production_type": TSO_TYPES[tech], "forecast_type": "day-ahead",
                                             "start": f"{a:%Y-%m-%d}", "end": f"{b:%Y-%m-%d}"},
                  raw_dir, f"tso_{country}_{tech}_{m0:%Y%m}_{b:%Y%m%d}")
        if js:
            frames.append(parse_tso_forecast(js))
    if not frames:
        return pd.Series(dtype="float64")
    s = pd.concat(frames)
    return s[~s.index.duplicated(keep="last")].sort_index()
