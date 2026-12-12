"""Backtest: day-ahead daily state solar+wind energy from a blend of weather
models (ECMWF IFS, ECMWF AIFS, DWD ICON, NOAA GFS) vs each model alone and vs
persistence. Same states, windows, timing and stop rule as M1
(services/research/backtest); the verdict uses held-out windows only.

    python -m services.research.blend_backtest.run --out out
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from data.sources import open_meteo, re_fused
from features.accuracy import nmae, skill
from features.blend import equal_blend, inverse_error_blend
from features.day_ahead import rolling_calibrated_forecast, rolling_ols_forecast, solar_proxy, wind_power_proxy
from layers.state_points import POINTS
from services.research.backtest import CAL_DAYS, DEV, HELD_OUT, STATE_NAMES, STOP_SKILL, WX_RANGE, match_state

# First name that works per model is used; alternatives cover Open-Meteo naming differences.
MODELS = {
    "ifs": ["ecmwf_ifs025"],
    "aifs": ["ecmwf_aifs025_single", "ecmwf_aifs025"],
    "icon": ["icon_global", "icon_seamless"],
    "gfs": ["gfs_global", "gfs_seamless"],
}


def fetch_point(args):
    key, names, lat, lon = args
    errors = []
    for name in names:
        try:
            df, method = open_meteo.day_ahead_hourly(lat, lon, *WX_RANGE, model=name, allow_fallback=False)
            if df["shortwave_radiation"].notna().mean() > 0.5:
                return key, lat, lon, df, method
            errors.append(f"{name}: mostly empty")
        except Exception as exc:  # noqa: BLE001 - try the next name, record why
            errors.append(f"{name}: {exc!r}"[:300])
    return key, lat, lon, None, "; ".join(errors)


def fetch_all(out: Path) -> tuple[dict, dict]:
    points = {(lat, lon) for st in POINTS.values() for tech in st.values() for lat, lon in tech}
    jobs = [(k, names, lat, lon) for k, names in MODELS.items() for lat, lon in sorted(points)]
    wx, log = {}, {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for key, lat, lon, df, method in pool.map(fetch_point, jobs):
            log[f"{key}@{lat},{lon}"] = method
            if df is not None:
                wx[(key, lat, lon)] = df
                cache = out / "weather"
                cache.mkdir(exist_ok=True)
                df.to_parquet(cache / f"{key}_{lat}_{lon}.parquet")
    (out / "weather_log.json").write_text(json.dumps(log, indent=2))
    return wx, log


def proxies(wx, model, state, start, end):
    s = [solar_proxy(wx[(model, la, lo)].loc[start:end, "shortwave_radiation"])
         for la, lo in POINTS[state]["solar"] if (model, la, lo) in wx]
    w = [wind_power_proxy(wx[(model, la, lo)].loc[start:end, "wind_speed_100m"])
         for la, lo in POINTS[state]["wind"] if (model, la, lo) in wx]
    if not s or not w:
        return None
    return pd.DataFrame({"solar_proxy": pd.concat(s, axis=1).mean(axis=1), "wind_proxy": pd.concat(w, axis=1).mean(axis=1)})


def run_window(panel, cols, wx, models, state, start, end, lag=2):
    ent = match_state(panel[cols["state"]], STATE_NAMES[state])
    p = panel[panel[cols["state"]] == ent].copy()
    p.index = pd.to_datetime(p[cols["date"]]).dt.tz_localize(None).dt.normalize()
    cal_start = (pd.Timestamp(start) - pd.Timedelta(days=2 * CAL_DAYS + 3)).date().isoformat()
    d = p.loc[cal_start:end, [cols["solar"], cols["wind"]]].astype(float)
    d.columns = ["solar", "wind"]
    fc = {"solar": {}, "wind": {}}
    for m in models:
        px = proxies(wx, m, state, cal_start, end)
        if px is None:
            continue
        px.index = px.index.normalize()
        px = px.reindex(d.index)
        fc["solar"][m] = rolling_calibrated_forecast(d["solar"], px["solar_proxy"], window=14, lag_days=lag)
        fc["wind"][m] = rolling_ols_forecast(d["wind"], (px["wind_proxy"] ** (1 / 3)).to_frame(), window=CAL_DAYS, lag_days=lag)
    out, weights = {}, {}
    for tech in ("solar", "wind"):
        f = pd.DataFrame(fc[tech])
        out[f"{tech}_persist"] = d[tech].shift(lag)
        for m in f:
            out[f"{tech}_{m}"] = f[m]
        out[f"{tech}_equal"] = equal_blend(f)
        out[f"{tech}_blend"], weights[tech] = inverse_error_blend(d[tech], f, window=CAL_DAYS, lag_days=lag)
    o = pd.DataFrame(out)
    o["solar"], o["wind"] = d["solar"], d["wind"]
    o["re"] = o["solar"] + o["wind"]
    for v in ["persist", "equal", "blend", *fc["solar"].keys()]:
        if f"solar_{v}" in o and f"wind_{v}" in o:
            o[f"re_{v}"] = o[f"solar_{v}"] + o[f"wind_{v}"]
    o["re_persist"] = o["re"].shift(lag)
    o = o.loc[start:end]
    rows = []
    for tech in ("solar", "wind", "re"):
        base = nmae(o[tech], o[f"{tech}_persist"])
        for v in [c[len(tech) + 1:] for c in o.columns if c.startswith(f"{tech}_") and c != f"{tech}_persist"]:
            e = nmae(o[tech], o[f"{tech}_{v}"])
            rows.append({"state": state, "window": f"{start}..{end}", "role": "dev" if (start, end) == DEV else "held_out",
                         "tech": tech, "forecast": v, "nmae": round(e, 4), "nmae_persistence": round(base, 4),
                         "skill": round(skill(e, base), 3)})
    w = pd.concat({t: weights[t].loc[start:end] for t in weights}, axis=1)
    o.insert(0, "state", state)
    w.insert(0, "state", state)
    return pd.DataFrame(rows), o, w


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    ap.add_argument("--raw", default="raw")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    panel = re_fused.load_panel(re_fused.download_panel(Path(args.raw)))
    cols = re_fused.pick_columns(panel)
    wx, log = fetch_all(out)
    models = sorted({k for k, _, _ in wx})
    print("models with data:", models)
    scores, daily, weights = [], [], []
    for s, e in [DEV, *HELD_OUT]:
        for st in POINTS:
            try:
                sc, d, w = run_window(panel, cols, wx, models, st, s, e)
                scores.append(sc)
                daily.append(d)
                weights.append(w)
            except Exception as exc:  # noqa: BLE001 - record and continue other states
                print(f"FAILED {st} {s}..{e}: {exc!r}")
    scores = pd.concat(scores, ignore_index=True)
    scores.to_csv(out / "scores.csv", index=False)
    pd.concat(daily).to_csv(out / "daily.csv")
    pd.concat(weights).to_csv(out / "weights.csv")
    ho = scores[(scores.role == "held_out") & (scores.tech == "re")]
    table = ho.pivot_table(index=["state", "window"], columns="forecast", values="skill")
    table.to_csv(out / "held_out_skill_re.csv")
    blend_ok = (ho[ho.forecast == "blend"]["skill"] >= STOP_SKILL)
    summary = {"models_requested": MODELS, "models_with_data": models,
               "verdict_blend": "PASS" if len(blend_ok) and blend_ok.all() else f"{int(blend_ok.sum())}/{len(blend_ok)} pass",
               "held_out_skill_re": table.round(3).reset_index().to_dict("records")}
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
    print(table.round(3).to_string())
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
