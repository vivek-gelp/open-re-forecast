"""Replay the 0-6 h solar nowcast on past cloudy periods.

Truth: satellite-derived GHI (Himawari-9, Open-Meteo archive) averaged over
each state's solar cluster points, 15-min. Compared, per lead time 15 min..6 h:
  nwp       ECMWF IFS day-ahead run (Open-Meteo previous-runs, clear-sky shaped)
  persist   satellite clear-sky index held from issue time
  blend     exp(-lead/tau) * persist + (1 - weight) * nwp, tau fitted on the dev period
Ramps: a cloud-driven change (beyond the sun's own path) of more than 15% of
the state's clear-sky peak within 1 h, in daylight.
A ramp at t counts as warned at lead L if the forecast issued at t-L shows a
change of more than half that size over the same hour, in the same direction.

    python -m services.research.nowcast_replay.run --out out
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from data.sources import open_meteo
from features.accuracy import nmae
from features.nowcast import clear_sky_index
from layers.state_points import POINTS
from layers.weather_points import to_15min

DEV = ("2025-07-01", "2025-07-14")
TEST = [("2025-07-15", "2025-08-15"), ("2025-12-15", "2026-01-15")]
LEADS = list(range(1, 25))  # blocks of 15 min
TAUS = [0.5, 1, 1.5, 2, 3, 4, 6]


def state_frames(state, start, end):
    sat, nwp, cs = [], [], []
    for lat, lon in POINTS[state]["solar"]:
        s = open_meteo.satellite_15min(lat, lon, start, end)["ghi_sat"]
        s.index = s.index.tz_localize("Asia/Kolkata")
        h, _ = open_meteo.day_ahead_hourly(lat, lon, start, end)
        h = h.rename(columns={"shortwave_radiation": "ghi_wm2", "wind_speed_100m": "ws100", "temperature_2m": "t2m_c"})
        h.index = h.index.tz_localize("Asia/Kolkata").tz_convert("UTC")
        h["interval_h"] = 1.0
        f = to_15min(h, lat, lon)
        # Open-Meteo 15-min satellite values are backward means; align to block start
        s = s.shift(-1, freq="15min")
        sat.append(s)
        nwp.append(f["ghi_wm2"])
        cs.append(f["ghi_clearsky_wm2"])
    df = pd.DataFrame({"sat": pd.concat(sat, axis=1).mean(axis=1), "nwp": pd.concat(nwp, axis=1).mean(axis=1),
                       "cs": pd.concat(cs, axis=1).mean(axis=1)}).dropna()
    return df


def forecasts(df, lead, tau):
    k = clear_sky_index(df.sat, df.cs)
    persist = (k.shift(lead) * df.cs).where(df.cs > 50, df.nwp)
    persist = persist.fillna(df.nwp)
    w = np.exp(-(lead / 4) / tau)
    return {"nwp": df.nwp, "persist": persist, "blend": w * persist + (1 - w) * df.nwp}


def score(df, tau):
    day = df.cs > 50
    rows = []
    cap = df.cs.max()
    k_true = clear_sky_index(df.sat, df.cs).fillna(0)
    # cloud-driven change over 1 h: total change minus what the sun's path alone would give
    truth_ramp = (df.sat - df.sat.shift(4)) - k_true.shift(4) * (df.cs - df.cs.shift(4))
    ramps = (truth_ramp.abs() > 0.15 * cap) & day
    for lead in LEADS:
        fc = forecasts(df, lead, tau)
        r = {"lead_min": lead * 15}
        kk = clear_sky_index(df.sat, df.cs).shift(lead)
        w = np.exp(-(lead / 4) / tau)
        k_nwp = clear_sky_index(df.nwp, df.cs).fillna(0)
        change = {"nwp": (df.nwp - df.nwp.shift(4)) - k_nwp.shift(4) * (df.cs - df.cs.shift(4))}
        change["persist"] = (kk * 0.0).fillna(0.0)  # holding cloudiness can never foresee a cloud change
        change["blend"] = w * change["persist"] + (1 - w) * change["nwp"]
        for k, f in fc.items():
            r[f"nmae_{k}"] = round(nmae(df.sat[day], f[day]), 4)
            c = change[k]
            hit = ramps & (np.sign(c) == np.sign(truth_ramp)) & (c.abs() > 0.075 * cap)
            r[f"ramp_hit_{k}"] = round(float(hit.sum() / max(1, ramps.sum())), 3)
        r["n_ramps"] = int(ramps.sum())
        rows.append(r)
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    summary = {}
    for st in POINTS:
        dev = state_frames(st, *DEV)
        best = min(TAUS, key=lambda t: score(dev, t)[["nmae_blend"]].mean().iloc[0])
        summary[st] = {"tau_h": best}
        for s, e in TEST:
            try:
                df = state_frames(st, s, e)
                sc = score(df, best)
                sc.insert(0, "window", f"{s}..{e}")
                sc.insert(0, "state", st)
                sc.to_csv(out / f"scores_{st}_{s}.csv", index=False)
                pick = sc[sc.lead_min.isin([15, 30, 60, 120, 180, 360])]
                summary[st][f"{s}..{e}"] = pick.drop(columns=["state", "window"]).to_dict("records")
                print(st, s, e, "tau", best)
                print(pick.to_string(index=False))
            except Exception as exc:  # noqa: BLE001
                summary[st][f"{s}..{e}"] = repr(exc)
                print("FAILED", st, s, e, repr(exc))
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
