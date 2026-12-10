"""Fetch archived day-ahead forecasts (what the model said one day before).

Uses the Previous Runs API (`*_previous_day1` variables): the value for hour h
from the run issued about 24 h earlier. Falls back to the Historical Forecast
API (shortest lead time, optimistic) and records which one was used, so the
backtest never silently scores itself on near-analysis data.
"""
from __future__ import annotations

import time

import pandas as pd
import requests

PREV = "https://previous-runs-api.open-meteo.com/v1/forecast"
HIST = "https://historical-forecast-api.open-meteo.com/v1/forecast"
VARS = ("shortwave_radiation", "wind_speed_100m", "temperature_2m")


def _get(url, params, tries=3, timeout=300):
    for i in range(tries):
        try:
            r = requests.get(url, params=params, timeout=timeout)
        except requests.exceptions.Timeout:
            time.sleep(15 * (i + 1))
            continue
        if r.status_code == 429:
            time.sleep(10 * (i + 1))
            continue
        r.raise_for_status()
        return r.json()
    raise TimeoutError(f"{url} gave no answer after {tries} tries")


def day_ahead_hourly(lat: float, lon: float, start: str, end: str, model: str = "ecmwf_ifs025",
                     allow_fallback: bool = True) -> tuple[pd.DataFrame, str]:
    """Hourly GHI (W/m2), 100 m wind (m/s), 2 m temp (C) in Asia/Kolkata. Returns (frame, method)."""
    base = {"latitude": lat, "longitude": lon, "start_date": start, "end_date": end,
            "wind_speed_unit": "ms", "timezone": "Asia/Kolkata", "models": model}
    try:
        js = _get(PREV, {**base, "hourly": ",".join(f"{v}_previous_day1" for v in VARS)})
        h = js["hourly"]
        df = pd.DataFrame({v: h[f"{v}_previous_day1"] for v in VARS}, index=pd.to_datetime(h["time"]))
        if df["shortwave_radiation"].notna().mean() > 0.9:
            return df, f"previous_runs_day1:{model}"
    except Exception as exc:  # noqa: BLE001 - fall back and record why
        print(f"previous-runs failed at {lat},{lon} ({model}): {exc}")
        if not allow_fallback:
            raise
    if not allow_fallback:
        raise ValueError(f"previous-runs mostly empty for {model} at {lat},{lon}")
    js = _get(HIST, {**base, "hourly": ",".join(VARS)})
    h = js["hourly"]
    df = pd.DataFrame({v: h[v] for v in VARS}, index=pd.to_datetime(h["time"]))
    return df, f"historical_forecast:{model}"


SAT = "https://satellite-api.open-meteo.com/v1/archive"


def satellite_15min(lat: float, lon: float, start: str, end: str) -> pd.DataFrame:
    """Satellite-derived GHI (Himawari-9 over India) at 15-min resolution, IST. Research use only."""
    js = _get(SAT, {"latitude": lat, "longitude": lon, "start_date": start, "end_date": end, "timezone": "Asia/Kolkata",
                    "minutely_15": "shortwave_radiation", "models": "satellite_radiation_seamless"})
    m = js.get("minutely_15") or {}
    if not m:
        js = _get(SAT, {"latitude": lat, "longitude": lon, "start_date": start, "end_date": end, "timezone": "Asia/Kolkata",
                        "hourly": "shortwave_radiation", "models": "satellite_radiation_seamless"})
        m = js["hourly"]
    return pd.DataFrame({"ghi_sat": m["shortwave_radiation"]}, index=pd.to_datetime(m["time"]))
