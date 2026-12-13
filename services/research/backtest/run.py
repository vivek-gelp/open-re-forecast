"""Spike: is a weather-driven day-ahead forecast of daily state solar and wind
energy at least 20% better (NMAE) than persistence?

Actuals: RE-FUSED state-day panel (Grid-India PSP derived, CC BY 4.0).
Weather: Open-Meteo archived ECMWF IFS day-ahead runs (research use only).
States: Rajasthan, Gujarat, Tamil Nadu.

Windows. RE-FUSED state solar/wind (CEA daily RE report) ends 18 Nov 2025.
The model choice (solar: rolling median scale; wind: rolling least squares on
the cube root of the turbine proxy) was made after looking at the dev window
21 Aug - 18 Nov 2025 (run 48558799182, docs/decisions/0004). The verdict is
judged only on held-out windows the model was not tuned on: Jan-Mar 2025
(dry season, solar-led) and May-Jul 2025 (monsoon onset, wind season).

Timing rule. A day-ahead schedule for day d is issued on the morning of d-1,
when Grid-India's report for d-2 is the latest available. So the "realistic"
runs use actuals up to d-2 (lag 2); "lenient" runs use up to d-1 (lag 1).
The stop rule is judged on the realistic pair.

    python -m services.research.backtest.run --out out
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from data.sources import open_meteo, re_fused
from features.accuracy import nmae, skill
from features.day_ahead import (
    rolling_calibrated_forecast,
    rolling_ols_forecast,
    solar_proxy,
    wind_power_proxy,
)
from layers.state_points import POINTS

STATE_NAMES = {"IN-RJ": ["rajasthan", "rj"], "IN-GJ": ["gujarat", "gj"], "IN-TN": ["tamil nadu", "tamilnadu", "tn"]}
STOP_SKILL = 0.20
CAL_DAYS = 21
DEV = ("2025-08-21", "2025-11-18")
HELD_OUT = [("2025-01-01", "2025-03-31"), ("2025-05-01", "2025-07-31")]
WX_RANGE = ("2024-12-01", "2025-11-18")
_WX_CACHE: dict = {}


def match_state(values: pd.Series, names: list[str]) -> str:
    vals = values.dropna().astype(str).unique()
    for n in names:
        for v in vals:
            if v.strip().lower() == n or v.strip().lower().replace("_", " ") == n:
                return v
    for v in vals:
        if names[0] in v.lower():
            return v
    raise KeyError(f"No entity matches {names}; entities: {sorted(vals)}")


def _weather(lat, lon):
    """One fetch per point for the whole backtest range, reused by every window."""
    if (lat, lon) not in _WX_CACHE:
        _WX_CACHE[(lat, lon)] = open_meteo.day_ahead_hourly(lat, lon, *WX_RANGE)
    return _WX_CACHE[(lat, lon)]


def weather_proxies(state: str, start: str, end: str) -> tuple[pd.DataFrame, set]:
    methods, solar, wind = set(), [], []
    for lat, lon in POINTS[state]["solar"]:
        df, m = _weather(lat, lon)
        methods.add(m)
        solar.append(solar_proxy(df.loc[start:end, "shortwave_radiation"]))
    for lat, lon in POINTS[state]["wind"]:
        df, m = _weather(lat, lon)
        methods.add(m)
        wind.append(wind_power_proxy(df.loc[start:end, "wind_speed_100m"]))
    return pd.DataFrame({"solar_proxy": pd.concat(solar, axis=1).mean(axis=1),
                         "wind_proxy": pd.concat(wind, axis=1).mean(axis=1)}), methods


def run_window(panel, cols, state, start, end):
    ent = match_state(panel[cols["state"]], STATE_NAMES[state])
    p = panel[panel[cols["state"]] == ent].copy()
    p.index = pd.to_datetime(p[cols["date"]]).dt.tz_localize(None).dt.normalize()
    cal_start = (pd.Timestamp(start) - pd.Timedelta(days=CAL_DAYS + 3)).date().isoformat()
    p = p.loc[cal_start:end, [cols["solar"], cols["wind"], cols["demand"]]].astype(float)
    p.columns = ["solar", "wind", "demand"]
    wx, methods = weather_proxies(state, cal_start, end)
    wx.index = wx.index.tz_localize(None).normalize() if wx.index.tz is not None else wx.index.normalize()
    d = p.join(wx, how="left")
    for lag in (1, 2):
        d[f"solar_model_l{lag}"] = rolling_calibrated_forecast(d["solar"], d["solar_proxy"], window=14, lag_days=lag)
        d[f"wind_model_l{lag}"] = rolling_ols_forecast(d["wind"], (d["wind_proxy"] ** (1 / 3)).to_frame(), window=CAL_DAYS, lag_days=lag)
        for tech in ("solar", "wind"):
            d[f"{tech}_persist_l{lag}"] = d[tech].shift(lag)
    d["re"] = d["solar"] + d["wind"]
    for lag in (1, 2):
        d[f"re_model_l{lag}"] = d[f"solar_model_l{lag}"] + d[f"wind_model_l{lag}"]
        d[f"re_persist_l{lag}"] = d["re"].shift(lag)
    d = d.loc[start:end]
    rows = []
    for tech in ("solar", "wind", "re"):
        for lag in (1, 2):
            em, ep = nmae(d[tech], d[f"{tech}_model_l{lag}"]), nmae(d[tech], d[f"{tech}_persist_l{lag}"])
            rows.append({"state": state, "entity": ent, "window": f"{start}..{end}",
                         "role": "dev" if (start, end) == DEV else "held_out", "tech": tech,
                         "timing": "realistic(d-2)" if lag == 2 else "lenient(d-1)",
                         "nmae_model": round(em, 4), "nmae_persistence": round(ep, 4),
                         "skill": round(skill(em, ep), 3),
                         "n_days": int(d[[tech, f"{tech}_model_l{lag}"]].dropna().shape[0]),
                         "mean_actual_gwh": round(float(d[tech].mean()), 2)})
    d.insert(0, "state", state)
    return pd.DataFrame(rows), d, methods


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    ap.add_argument("--raw", default="raw")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    try:
        dest = re_fused.download_panel(Path(args.raw))
    finally:
        for f in Path(args.raw).glob("re_fused/*/zip_listing.txt"):
            (out / "zip_listing.txt").write_text(f.read_text())
    panel = re_fused.load_panel(dest)
    (out / "columns.txt").write_text("\n".join(map(str, panel.columns)))
    reg = next(dest.glob("FIELD_REGISTRY.csv"), None)
    if reg:
        pd.read_csv(reg).to_csv(out / "field_registry.csv", index=False)
    (out / "manifest.json").write_text((dest / "manifest.json").read_text())
    cols = re_fused.pick_columns(panel)
    print("columns used:", cols)

    windows = [DEV, *HELD_OUT]
    scores, daily, methods = [], [], set()
    for s, e in windows:
        for st in POINTS:
            try:
                sc, d, m = run_window(panel, cols, st, s, e)
                scores.append(sc)
                daily.append(d)
                methods |= m
            except Exception as exc:  # noqa: BLE001 - record and continue other states
                print(f"FAILED {st} {s}..{e}: {exc!r}")
                scores.append(pd.DataFrame([{"state": st, "window": f"{s}..{e}", "error": repr(exc)}]))
    scores = pd.concat(scores, ignore_index=True)
    scores.to_csv(out / "scores.csv", index=False)
    if daily:
        pd.concat(daily).to_csv(out / "daily.csv")
    real = scores[(scores.get("timing") == "realistic(d-2)") & (scores.get("tech") == "re") & (scores.get("role") == "held_out")]
    verdict = "PASS" if len(real) and (real["skill"] >= STOP_SKILL).all() else "FAIL or partial"
    meta = {"columns_used": cols, "weather_methods": sorted(methods), "windows": windows,
            "stop_rule": f"skill >= {STOP_SKILL} vs persistence on solar+wind, realistic timing, every state, held-out windows only",
            "held_out_skill": real[["state", "window", "skill"]].to_dict("records") if len(real) else [],
            "verdict": verdict}
    (out / "summary.json").write_text(json.dumps(meta, indent=2, default=str))
    print(scores.to_string())
    print(json.dumps(meta, indent=2, default=str))


if __name__ == "__main__":
    main()
