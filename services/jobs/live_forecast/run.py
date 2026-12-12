"""Fetch the latest ECMWF IFS, ECMWF AIFS and NOAA GFS runs, forecast 15-min
solar and wind per state for today, D+1 and D+2 (IST), blend the models and
write JSON for the site and API.

    python -m services.jobs.live_forecast.run --out site-data --raw raw

Writes site-data/forecast/latest.json and site-data/forecast/history/<issue>.json.
A model that fails is left out and listed under models_failed; the job fails
only if no model succeeds.
"""
from __future__ import annotations

import argparse
import json
import traceback
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from data.sources import REGIONS, ecmwf_open, gfs
from features.demand import daily_demand
from features.live_state import MODEL_VERSION, blend_models, daily_summary, model_blocks
from layers import state_capacity
from layers.state_points import POINTS
from layers.weather_grid import build_grid, load_grid
from layers.weather_points import to_15min

STATE_NAMES = {"IN-RJ": "Rajasthan", "IN-GJ": "Gujarat", "IN-TN": "Tamil Nadu"}
SOURCES = {
    "ifs": {"name": "ECMWF IFS open data", "licence": "CC BY 4.0, Copyright ECMWF"},
    "aifs": {"name": "ECMWF AIFS open data", "licence": "CC BY 4.0, Copyright ECMWF"},
    "gfs": {"name": "NOAA GFS 0.25 deg", "licence": "US public domain"},
}


def all_points():
    return sorted({p for st in POINTS.values() for tech in st.values() for p in tech})


def write_grids(key: str, per_region: dict, run, raw: Path, grid_dir: Path) -> None:
    """One weather/v1 grid file per region: <grid_dir>/<region>/<model>.npz. A grid failure never drops the
    model from the state forecast. GFS is fetched per region, so non-India regions are fetched here."""
    kind = "gfs" if key == "gfs" else "ecmwf"
    if key == "gfs":
        for region in REGIONS:
            if region not in per_region:
                try:
                    gfs.fetch_region_grid(region, run, raw, per_region)
                except Exception as exc:  # noqa: BLE001
                    print(f"gfs {region} fetch FAILED: {exc!r}")
    for region, steps in per_region.items():
        try:
            build_grid(steps, run, kind, grid_dir / region / f"{key}.npz")
        except Exception as exc:  # noqa: BLE001
            print(f"{key} {region} grid FAILED: {exc!r}")


def fetch_models(raw: Path, grid_dir: Path | None = None):
    pts = all_points()
    got, failed = {}, {}
    grids = {k: {} for k in ("ifs", "aifs", "gfs")}
    fetchers = {"ifs": lambda: ecmwf_open.fetch_point_series("ifs", pts, raw, grids["ifs"]),
                "aifs": lambda: ecmwf_open.fetch_point_series("aifs", pts, raw, grids["aifs"]),
                "gfs": lambda: gfs.fetch_point_series(pts, raw, grids["gfs"])}
    for key, fn in fetchers.items():
        try:
            series, run, label = fn()
            got[key] = {"series": series, "run": run, "label": label}
            if grid_dir is not None:
                write_grids(key, grids[key], run, raw, grid_dir)
            grids[key] = None
            print(f"{key}: {label}")
        except Exception:  # noqa: BLE001 - keep other models
            failed[key] = traceback.format_exc()[-600:]
            print(f"{key} FAILED:\n{failed[key]}")
    return got, failed


def write_zone_forecast(grid_dir: Path, out: Path, issued) -> None:
    """European zone wind/solar (features.zone_wind_solar) from the Europe IFS, AIFS and GFS grids. Only a 00Z run is used (the models
    are trained on it); after a 12Z run the previous zones forecast stays in place. Never fails the India forecast."""
    from features.zone_wind_solar import NotA00ZRun, forecast_all, load_models

    grids = {m: load_grid(grid_dir / "eu" / f"{m}.npz") for m in ("ifs", "aifs", "gfs") if (grid_dir / "eu" / f"{m}.npz").exists()}
    models = load_models()
    if not grids or not models:
        print("zones: no Europe IFS/AIFS grid or no trained zone models; skipped")
        return
    try:
        doc = forecast_all(grids, pd.Timestamp(issued), models)
    except NotA00ZRun as exc:
        print(f"zones: {exc}; previous zones forecast kept")
        return
    except Exception:  # noqa: BLE001
        print(f"zones FAILED:\n{traceback.format_exc()[-600:]}")
        return
    (out / "zones" / "history").mkdir(parents=True, exist_ok=True)
    text = json.dumps(doc, separators=(",", ":"))
    (out / "zones" / "latest.json").write_text(text)
    (out / "zones" / "history" / f"{pd.Timestamp(doc['run']):%Y%m%dT%H}Z.json").write_text(text)
    for code, z in doc["zones"].items():
        h = z["hourly"]
        day = [v for v, keep in zip(h["wind_solar_total_mw"], z["in_delivery_day"], strict=True) if keep]
        print(f"zone {code} {z['delivery_day']}: wind+solar {sum(day) / 1000:.1f} GWh")


def block_records(df: pd.DataFrame) -> list[dict]:
    recs = []
    for ts, row in df.iterrows():
        r = {"start": ts.isoformat(), "block": int(ts.hour * 4 + ts.minute // 15 + 1)}
        r.update({k: (None if pd.isna(v) else round(float(v), 1)) for k, v in row.items()})
        recs.append(r)
    return recs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="site-data")
    ap.add_argument("--raw", default="raw")
    args = ap.parse_args()
    out = Path(args.out) / "forecast"
    (out / "history").mkdir(parents=True, exist_ok=True)
    issued = datetime.now(UTC).replace(microsecond=0)
    got, failed = fetch_models(Path(args.raw), Path(args.out) / "grids")
    if not got:
        raise SystemExit("No weather model succeeded")
    write_zone_forecast(Path(args.out) / "grids", out, issued)
    caps = state_capacity.load()
    today = pd.Timestamp(issued).tz_convert("Asia/Kolkata").normalize()
    end = today + pd.Timedelta(days=3)
    states = {}
    for st in POINTS:
        cap = {t: state_capacity.capacity_mw(st, t) for t in ("solar", "wind")}
        per_model = {}
        for key, m in got.items():
            sp = [to_15min(m["series"][p], *p) for p in POINTS[st]["solar"]]
            wp = [to_15min(m["series"][p], *p) for p in POINTS[st]["wind"]]
            per_model[key] = model_blocks(st, sp, wp, cap, model=key)
        bl = blend_models(per_model, cap)
        # demand: mean of models' load-centre temperatures
        temps = []
        for p in POINTS[st]["load"]:
            temps.append(pd.concat([to_15min(m["series"][p], *p)["t2m_c"] for m in got.values()], axis=1).mean(axis=1))
        dem = daily_demand(st, temps)
        bl = bl[(bl.index >= today) & (bl.index < end)]
        summ = daily_summary(bl)
        summ = summ[summ.blocks == 96].join(dem, how="left")
        summ["re_share_pct"] = (100 * summ.re_gwh / summ.demand_gwh).round(1)
        summ["residual_gwh"] = (summ.demand_gwh - summ.re_gwh).round(1)
        summ["evening_gap_mw"] = (summ.peak_demand_mw - summ.wind_evening_mw).round(0)
        summ = summ.round(1)
        crow = caps[caps.state_code == st]
        states[st] = {
            "name": STATE_NAMES[st], "country_code": "IND",
            "capacity": {r.technology: {"mw": r.capacity_mw, "as_of": r.as_of, "source_url": r.source_url} for r in crow.itertuples()},
            "days": [{"date": str(d), **{k: (None if pd.isna(v) else float(v)) for k, v in r.items()}} for d, r in summ.iterrows()],
            "blocks": block_records(bl),
        }
    doc = {
        "contract": "state-forecast/v1", "model_version": MODEL_VERSION, "issue_time": issued.isoformat(),
        "issue_time_ist": pd.Timestamp(issued).tz_convert("Asia/Kolkata").isoformat(),
        "models": {k: {"run": v["run"].isoformat(), "label": v["label"], **SOURCES[k]} for k, v in got.items()},
        "models_failed": sorted(failed),
        "demand_method": "Daily energy met and peak demand from a temperature and calendar model fitted on 2019-2024 Grid-India "
                     "data (RE-FUSED); not yet anchored to recent actuals; 4-9% error on 2025 data, probably larger now. "
                     "Evening gap = day's peak demand minus "
                     "average wind 6-10 pm (solar is zero then); an upper bound, as the daily peak may fall in daytime.",
        "band_method": "provisional: fixed +/-20% solar, +/-35% wind, widened by model spread; NOT calibrated percentiles",
        "scored": False,
        "method": "Per-model 15-min solar (clear-sky-shaped GHI) and wind (turbine curve on 100 m wind) at cluster points, "
                  "scaled by state capacity and fixed factors fitted on Jan-Nov 2025 actuals "
                  "(not recalibrated daily yet); models averaged; p10/p90 from a "
                  "provisional band widened by model spread.",
        "attribution": "Weather: ECMWF open data (CC BY 4.0), NOAA GFS. Capacity: MNRE. "
                       "Calibration actuals: RE-FUSED (CC BY 4.0) from CEA/Grid-India.",
        "licence": "CC BY 4.0",
        "states": states,
    }
    text = json.dumps(doc, separators=(",", ":"))
    (out / "latest.json").write_text(text)
    (out / "history" / f"{issued:%Y%m%dT%H%M}Z.json").write_text(text)
    for st, s in states.items():
        print(st, [(d["date"], d["solar_gwh"], d["wind_gwh"]) for d in s["days"]])


if __name__ == "__main__":
    main()
