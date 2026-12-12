"""Score each issued zone forecast once its delivery day has ended (decision 0017).

    python -m services.jobs.zone_scoring.run --data <live-data checkout> [--days 10]

Reads forecast/zones/history/<run>.json, fetches the delivery day's hourly actuals and TSO day-ahead
forecasts from Energy-Charts, and writes:
  scores/zones/daily/<zone>/<delivery day>.json   one row per technology and series (re-scored if re-run)
  scores/zones.json                              public summary: rolling 7/30-day error per zone and series
Only our forecast errors and day counts are published, never the Energy-Charts series themselves.
"""
from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from data.sources import energy_charts
from layers.zones import ZONES

SERIES = ("wind_onshore", "wind_offshore", "solar", "wind_total", "wind_solar_total")


def score_day(zone_doc: dict, actual: pd.DataFrame, tso: dict[str, pd.Series], persistence: pd.DataFrame) -> list[dict]:
    """Rows for one zone and delivery day. actual/persistence: hourly MW per tech (UTC); tso: tech -> hourly MW."""
    h = zone_doc["hourly"]
    keep = np.array(zone_doc.get("in_delivery_day", [True] * len(h["time"])))
    t = pd.DatetimeIndex(h["time"])[keep]
    rows = []
    for series in SERIES:
        parts = {"wind_total": [p for p in ("wind_onshore", "wind_offshore") if f"{p}_mw" in h],
                 "wind_solar_total": [p for p in ("wind_onshore", "wind_offshore", "solar") if f"{p}_mw" in h]}.get(series, [series])
        if not parts or any(f"{p}_mw" not in h for p in parts) or any(p not in actual for p in parts):
            continue
        fc = sum(np.array(h[f"{p}_mw"], dtype=float)[keep] for p in parts)
        act = sum(actual[p].reindex(t).to_numpy(dtype=float) for p in parts)
        per = sum(persistence[p].reindex(t - pd.Timedelta(hours=48)).to_numpy(dtype=float) for p in parts) \
            if all(p in persistence for p in parts) else np.full(len(t), np.nan)
        ts = sum(tso[p].reindex(t).to_numpy(dtype=float) for p in parts) if all(len(tso.get(p, [])) for p in parts) \
            else np.full(len(t), np.nan)
        ok = np.isfinite(act) & np.isfinite(fc)
        if ok.sum() < 0.9 * len(t):
            continue  # actuals not complete yet: try again next run
        cap = sum(zone_doc["installed_mw"][p]["mw"] for p in parts)
        row = {"series": series, "hours": int(ok.sum()), "installed_mw": cap,
               "energy_gwh": round(float(act[ok].sum()) / 1000, 2), "forecast_gwh": round(float(fc[ok].sum()) / 1000, 2),
               "mae_mw": round(float(np.abs(fc - act)[ok].mean()), 1), "bias_mw": round(float((fc - act)[ok].mean()), 1)}
        for name, other in (("persistence", per), ("tso", ts)):
            both = ok & np.isfinite(other)
            if both.sum() >= 0.9 * len(t):
                row[f"{name}_mae_mw"] = round(float(np.abs(other - act)[both].mean()), 1)
                row[f"ours_mae_on_{name}_hours_mw"] = round(float(np.abs(fc - act)[both].mean()), 1)
        rows.append(row)
    return rows


def summarise(daily: dict[str, list[dict]], now: datetime) -> dict:
    """daily: zone -> rows with 'day'. Rolling 7- and 30-day error as % of installed capacity, and skill vs baselines."""
    out = []
    for zone, rows in daily.items():
        df = pd.DataFrame(rows)
        if df.empty:
            continue
        df["day"] = pd.to_datetime(df["day"])
        last = df["day"].max()
        for window in (7, 30):
            w = df[df["day"] > last - pd.Timedelta(days=window)]
            for series, g in w.groupby("series"):
                r = {"zone": zone, "series": series, "window_days": window, "n_days": int(len(g)),
                     "nmae_pct_of_capacity": round(100 * float((g["mae_mw"] / g["installed_mw"]).mean()), 2),
                     "bias_mw": round(float(g["bias_mw"].mean()), 1)}
                for base in ("persistence", "tso"):
                    if f"{base}_mae_mw" in g and g[f"{base}_mae_mw"].notna().any():
                        gg = g[g[f"{base}_mae_mw"].notna()]
                        ratio = gg[f"ours_mae_on_{base}_hours_mw"].sum() / gg[f"{base}_mae_mw"].sum()
                        r[f"skill_vs_{base}_pct"] = round(100 * (1 - ratio), 1)
                out.append(r)
    return {"contract": "zone-scores/v1", "generated_at": now.isoformat(), "truth": {
        "source_id": "energy_charts", "name": "Energy-Charts (Fraunhofer ISE)", "licence": "CC BY 4.0",
        "attribution": "Actuals and TSO forecasts: Energy-Charts, Fraunhofer ISE (derived error figures only)"},
        "note": "nMAE is the hourly mean absolute error over the delivery day as % of installed capacity, averaged over days. "
                "Persistence is the same hour two days earlier (known at the 08:00 UTC issue time). The TSO forecast is "
                "published after the day-ahead gate, so beating it before the gate is the bar that matters.",
        "summary": out}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--days", type=int, default=10)
    a = ap.parse_args(argv)
    data = Path(a.data)
    hist = sorted((data / "forecast" / "zones" / "history").glob("*.json"))
    now = datetime.now(UTC)
    cutoff = pd.Timestamp(now).normalize() - pd.Timedelta(days=a.days)
    todo = {}
    for p in hist:
        doc = json.loads(p.read_text())
        if pd.Timestamp(doc["run"]) < cutoff:
            continue
        for code, z in doc["zones"].items():
            end_local = pd.Timestamp(z["delivery_day"], tz=z["tz"]) + pd.Timedelta(days=1)
            if end_local.tz_convert("UTC") < pd.Timestamp(now) - pd.Timedelta(hours=2):
                todo.setdefault(code, []).append(z)
    daily_dir = data / "scores" / "zones" / "daily"
    for code, docs in todo.items():
        zc = ZONES.get(code)
        if zc is None:
            continue
        days = sorted(d["delivery_day"] for d in docs)
        start = str((pd.Timestamp(days[0]) - pd.Timedelta(days=3)).date())
        end = str((pd.Timestamp(days[-1]) + pd.Timedelta(days=1)).date())
        try:
            act = energy_charts.fetch_actuals(zc.ec_country, start, end)
            tso = {t: energy_charts.fetch_tso_forecast(zc.ec_country, t, start, end) for t in ("wind_onshore", "wind_offshore", "solar")}
        except Exception as exc:  # noqa: BLE001 - one zone failing never stops the others
            print(f"{code}: actuals unavailable ({exc!r}); will retry next run")
            continue
        for z in docs:
            rows = score_day(z, act, tso, act)
            if rows:
                (daily_dir / code).mkdir(parents=True, exist_ok=True)
                (daily_dir / code / f"{z['delivery_day']}.json").write_text(json.dumps(rows, indent=1))
                pct = ", ".join(f"{r['series']} {100 * r['mae_mw'] / r['installed_mw']:.1f}%" for r in rows)
                print(f"{code} {z['delivery_day']}: {pct}")
    daily = {}
    for zdir in sorted(daily_dir.glob("*")) if daily_dir.exists() else []:
        daily[zdir.name] = [dict(r, day=p.stem) for p in sorted(zdir.glob("*.json")) for r in json.loads(p.read_text())]
    (data / "scores").mkdir(parents=True, exist_ok=True)
    (data / "scores" / "zones.json").write_text(json.dumps(summarise(daily, now), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
