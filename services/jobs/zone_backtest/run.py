"""Train and walk-forward backtest the zone wind and solar models (decision 0017).

    python -m services.jobs.zone_backtest.run --out out [--start 2025-01-01] [--end 2026-12-10] [--zones DE,FR]

1. Archive: past ECMWF IFS 00Z runs (steps 21-48) from the AWS open-data bucket, cropped
   to 0.5 deg over layers.zones; one npz per day under --archive (cached between runs).
2. Actuals, installed capacity and TSO day-ahead forecasts per zone from Energy-Charts.
3. Walk-forward by month: each month is forecast by a model fitted only on earlier months,
   with the installed capacity known a month before (no look-ahead). Scored on the next
   local day (the day-ahead auction day) against persistence (same hour two days earlier,
   known at the 09:00 UTC issue time) and the TSOs' own day-ahead forecast.
4. Final model per zone fitted on all months -> out/models/<zone>.json.

Outputs: out/summary.json, out/report.md, out/models/*.json, out/backtest/<zone>.parquet
(hourly honest past forecasts), out/samples/ (small raw files for parser tests).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from data.sources import ecmwf_archive, energy_charts, gfs_archive
from features.zone_wind_solar import TECHS, ZoneModel, fit, hourly_features, predict, select_cells
from layers.zones import ZONES

FEATURE = {"wind_onshore": "wind", "wind_offshore": "wind", "solar": "solar"}
MIN_TRAIN_MONTHS = 3
TSO_MIN_SHARE = 0.5  # compare with the TSO only where it published at least half the hours


# ---------- 1. archive ----------
def _one_day(day: str, archive: str, model: str = "ifs") -> tuple[str, str]:
    path = Path(archive) / f"{day}.npz"
    marker = path.with_suffix(".missing")
    if path.exists():
        return day, "cached"
    if marker.exists():  # the bucket answered 403/404 before: do not ask again
        return day, f"missing: {marker.read_text().strip()}"
    try:
        d = gfs_archive.fetch_day(day) if model == "gfs" else ecmwf_archive.fetch_day(day, model)
    except (ecmwf_archive.MissingRun, gfs_archive.MissingRun) as exc:
        marker.write_text(str(exc))
        return day, f"missing: {exc}"
    except Exception as exc:  # noqa: BLE001
        return day, f"failed: {exc!r}"
    tmp = path.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, steps=d["steps"], lat=d["lat"], lon=d["lon"], ws100=d["ws100"].astype("float16"),
                        ghi_wm2=d["ghi_wm2"].astype("float16"))
    tmp.rename(path)
    return day, "fetched"


def build_archive(days: list[str], archive: Path, workers: int, model: str = "ifs", budget_min: float = 0) -> dict:
    """Fetch the days not yet on disk. With budget_min > 0, stop asking for new days after that many minutes:
    the archive is cached between runs, so the next run carries on where this one stopped."""
    archive.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + budget_min * 60 if budget_min > 0 else None
    hard_stop = deadline
    status = {}
    with ProcessPoolExecutor(workers) as ex:
        futs = {ex.submit(_one_day, d, str(archive), model): d for d in days}
        for n, f in enumerate(as_completed(futs), 1):
            if f.cancelled():
                continue
            day, st = f.result()
            status[day] = st
            if n % 50 == 0:
                print(f"archive {model} {n}/{len(days)}", flush=True)
            if deadline and time.monotonic() > deadline:
                stopped = sum(g.cancel() for g in futs)
                if stopped:
                    print(f"archive {model}: time budget used, {stopped} days left for the next run", flush=True)
                deadline = None
    for f, d in futs.items():
        if f.cancelled():
            status[d] = "skipped: time budget"
    retry = [d for d, st in status.items() if st.startswith("failed")]
    in_time = hard_stop is None or time.monotonic() < hard_stop
    if retry and in_time and not any(st.startswith("skipped") for st in status.values()):  # S3 throttling: one slower pass
        print(f"archive {model}: retrying {len(retry)} failed days", flush=True)
        with ProcessPoolExecutor(max(1, workers // 4)) as ex:
            futs = {ex.submit(_one_day, d, str(archive), model): d for d in retry}
            for f in as_completed(futs):
                if f.cancelled():
                    continue
                day, st = f.result()
                status[day] = st
                if hard_stop and time.monotonic() > hard_stop:
                    left = sum(g.cancel() for g in futs)
                    print(f"archive {model}: time budget used in the retry pass, {left} days left for the next run", flush=True)
                    hard_stop = None
    return status


def load_archive(days: list[str], archive: Path) -> dict:
    keep, ws, ghi, lat, lon, steps = [], [], [], None, None, None
    for d in days:
        p = archive / f"{d}.npz"
        if not p.exists():
            continue
        with np.load(p) as z:
            lat, lon, steps = z["lat"], z["lon"], z["steps"]
            ws.append(z["ws100"])
            ghi.append(z["ghi_wm2"])
        keep.append(d)
    return {"days": keep, "lat": lat, "lon": lon, "steps": steps, "ws100": np.stack(ws), "ghi_wm2": np.stack(ghi)}


# ---------- 2. features ----------
def zone_features(arc: dict, box) -> dict:
    ii, jj = select_cells(arc["lat"], arc["lon"], box)
    cl, cn = arc["lat"][ii].astype(float), arc["lon"][jj].astype(float)
    rows = []
    for n, d in enumerate(arc["days"]):
        run = pd.Timestamp(d, tz="UTC")
        ws = arc["ws100"][n][:, ii, jj].astype("float64")
        gh = arc["ghi_wm2"][n][:, ii, jj].astype("float64")
        t, w, s = hourly_features(run, arc["steps"], ws, gh, cl, cn)
        rows.append((run, t, w, s))
    return {"cell_lat": cl, "cell_lon": cn, "rows": rows}


# ---------- 3. backtest ----------
def _walk_forward(X: np.ndarray, y_cf: np.ndarray, runs: list) -> tuple[np.ndarray, np.ndarray]:
    """Each month predicted by a fit on earlier months only; plus the final fit on everything."""
    run_ts = pd.DatetimeIndex(runs).tz_convert(None)
    months = run_ts.to_period("M")
    preds = np.full(len(y_cf), np.nan)
    for m in sorted(set(months))[MIN_TRAIN_MONTHS:]:
        # a run's targets reach 47 h ahead, so the last two runs before the month would train on its first hours
        tr, te = run_ts <= m.start_time - pd.Timedelta(days=2), months == m
        try:
            w = fit(X[tr], y_cf[tr])
        except ValueError:
            continue
        preds[te] = predict(X[te], w)
    return preds, fit(X, y_cf)


def run_zone(z, arcs: dict, start: str, end: str, raw: Path, out: Path) -> dict:
    act = energy_charts.fetch_actuals(z.ec_country, start, end, raw / z.code)
    inst = energy_charts.fetch_installed(z.ec_country, raw / z.code)
    tso = {}
    for tech in TECHS:
        try:
            tso[tech] = energy_charts.fetch_tso_forecast(z.ec_country, tech, start, end, raw / z.code)
        except Exception as exc:  # noqa: BLE001
            print(f"{z.code} TSO {tech} unavailable: {exc!r}")
            tso[tech] = pd.Series(dtype="float64")
    feats = {m: zone_features(a, z.box) for m, a in arcs.items()}
    techs = [t for t in TECHS if t in act.columns and act[t].notna().sum() > 24 * 60 and act[t].max() > 10]
    result = {"zone": z.code, "name": z.name, "techs": techs, "models": list(arcs), "metrics": {}}
    models: dict = {m: {"techs": {}} for m in arcs}
    for tech in techs:
        per_model = []
        for m, f in feats.items():
            X, y_cf, times, runs, inst_lag = _stack(f, act[tech], inst.get(tech), z.tz, tech)
            if X is None:
                continue
            preds, w_all = _walk_forward(X, y_cf, runs)
            per_model.append(pd.DataFrame({"run": runs, "time": times, f"cf_{m}": preds, "installed_mw": inst_lag}))
            cap_now, cap_as_of = _capacity_now(inst, tech, act)
            models[m]["techs"][tech] = ZoneModel(z.code, tech, list(f["cell_lat"]), list(f["cell_lon"]), list(map(float, w_all)),
                                                 cap_now, cap_as_of, start, end, int(np.isfinite(y_cf).sum())).to_json()
        if not per_model:
            continue
        frame = per_model[0]
        for other in per_model[1:]:
            frame = frame.merge(other.drop(columns="installed_mw"), on=["run", "time"], how="outer")
        frame = frame.sort_values(["run", "time"]).reset_index(drop=True)
        ft = pd.DatetimeIndex(frame["time"])
        frame["installed_mw"] = _installed_hourly(inst.get(tech), ft, _running_max(act[tech], ft), 1)
        t = pd.DatetimeIndex(frame["time"])
        for m in feats:
            if f"cf_{m}" in frame:
                frame[f"forecast_{m}_mw"] = frame[f"cf_{m}"] * frame["installed_mw"]
        cf_cols = [c for c in frame if c.startswith("cf_")]
        frame["forecast_mw"] = frame[cf_cols].mean(axis=1, skipna=True) * frame["installed_mw"]
        frame["actual_mw"] = act[tech].reindex(t).values
        frame["persistence_mw"] = act[tech].reindex(t - pd.Timedelta(hours=48)).values
        frame["tso_mw"] = tso[tech].reindex(t).values if len(tso[tech]) else np.nan
        frame = frame[_eval_mask(frame) & _next_local_day(frame, z.tz)].drop(columns=cf_cols)
        (out / "backtest").mkdir(parents=True, exist_ok=True)
        frame.to_parquet(out / "backtest" / f"{z.code}_{tech}.parquet", index=False)
        result["metrics"][tech] = _metrics(frame)
        for m in feats:
            col = f"forecast_{m}_mw"
            if col in frame and tech in models[m]["techs"]:
                mm = _metrics(frame.assign(forecast_mw=frame[col])[frame[col].notna()])
                result["metrics"][tech][f"ours_{m}"] = mm.get("ours", {})
                models[m]["techs"][tech]["backtest"] = mm
    # a series that does not beat persistence in the walk-forward is reported but not served
    result["not_served"] = {t: m.get("skill_vs_persistence_pct") for t, m in result["metrics"].items()
                            if m.get("skill_vs_persistence_pct") is None or m["skill_vs_persistence_pct"] <= 0}
    for m in models.values():
        for t in result["not_served"]:
            m["techs"].pop(t, None)
    _totals(result, out, z.code, techs)
    write_hindcast(out, z.code, [t for t in techs if t not in result["not_served"]], "zone-ws-1.0")
    (out / "models").mkdir(parents=True, exist_ok=True)
    (out / "models" / f"{z.code}.json").write_text(json.dumps({
        "zone": z.code, "name": z.name, "tz": z.tz, "note": z.note, "blend": "mean of model capacity factors",
        "not_served": result["not_served"],
        "backtest": result["metrics"], "models": {m: v for m, v in models.items() if v["techs"]}}, indent=1))
    return result


def _capacity_now(inst: pd.DataFrame, tech: str, act: pd.DataFrame) -> tuple[float, str]:
    if tech in inst and inst[tech].notna().any():
        s = inst[tech].dropna()
        return float(s.iloc[-1]), str(s.index[-1].date())
    return float(np.nanmax(act[tech])), "max of actuals"


def _next_local_day(frame: pd.DataFrame, tz: str) -> np.ndarray:
    """Score only the hours of the next local day after the run day (the day-ahead auction day)."""
    run = pd.DatetimeIndex(frame["run"]).tz_convert(tz)
    t = pd.DatetimeIndex(frame["time"]).tz_convert(tz)
    return np.asarray((t.normalize() - run.normalize()) == pd.Timedelta(days=1))


def _installed_hourly(inst: pd.Series | None, times: pd.DatetimeIndex, fallback, lag_months: int) -> np.ndarray:
    """Installed MW at each time, as known then (lag_months later). Before the first capacity figure, or with none,
    `fallback` (a number, or a Series over `times` such as the running maximum of actuals) is used; never a later figure."""
    fb = fallback.reindex(times).values if isinstance(fallback, pd.Series) else np.full(len(times), float(fallback))
    if inst is None or inst.dropna().empty:
        return fb
    s = inst.dropna()
    s.index = s.index + pd.DateOffset(months=lag_months)
    vals = s.reindex(s.index.union(times.unique())).ffill().reindex(times).values
    return np.where(np.isnan(vals), fb, vals)


def _running_max(actual: pd.Series, times: pd.DatetimeIndex) -> pd.Series:
    """The largest output seen up to each time: a capacity stand-in that uses no later data."""
    a = actual.sort_index()
    a = a[~a.index.duplicated()]
    return a.cummax().reindex(a.index.union(times.unique())).ffill().reindex(times).bfill()


def _stack(feats, actual: pd.Series, inst: pd.Series | None, tz: str, tech: str):
    Xs, ts, runs = [], [], []
    for run, t, w, s in feats["rows"]:
        X = w if FEATURE[tech] == "wind" else s
        Xs.append(X)
        ts.extend(t)
        runs.extend([run] * len(t))
    if not Xs:
        return (None,) * 5
    X = np.vstack(Xs)
    times = pd.DatetimeIndex(ts)
    y = actual.reindex(times).values
    cap_fallback = _running_max(actual, times)
    inst_now = _installed_hourly(inst, times, cap_fallback, 0)
    inst_lag = _installed_hourly(inst, times, cap_fallback, 1)
    with np.errstate(divide="ignore", invalid="ignore"):
        y_cf = np.where(inst_now > 0, y / inst_now, np.nan)
    y_cf[(y_cf < 0) | (y_cf > 1.2)] = np.nan
    return X, y_cf, list(times), runs, inst_lag


def _eval_mask(frame: pd.DataFrame) -> np.ndarray:
    return frame["forecast_mw"].notna().values & frame["actual_mw"].notna().values


def _metrics(f: pd.DataFrame) -> dict:
    if f.empty:
        return {}
    cap = float(f["installed_mw"].mean())
    out = {"hours": int(len(f)), "from": str(pd.Timestamp(f["time"].min()).date()), "to": str(pd.Timestamp(f["time"].max()).date()),
           "installed_mw_mean": round(cap, 0)}
    for col, name in (("forecast_mw", "ours"), ("persistence_mw", "persistence"), ("tso_mw", "tso")):
        g = f[f[col].notna()]
        if len(g) < 24:
            continue
        err = g[col] - g["actual_mw"]
        out[name] = {"mae_mw": round(float(err.abs().mean()), 1), "nmae_pct_of_capacity": round(100 * float(err.abs().mean()) / cap, 2),
                     "bias_mw": round(float(err.mean()), 1), "rmse_mw": round(float(np.sqrt((err ** 2).mean())), 1), "hours": int(len(g))}
    both = f[f["tso_mw"].notna()]
    if len(both) >= 24:
        out["ours_on_tso_hours_mae_mw"] = round(float((both["forecast_mw"] - both["actual_mw"]).abs().mean()), 1)
    if "ours" in out and "persistence" in out:
        out["skill_vs_persistence_pct"] = round(100 * (1 - out["ours"]["mae_mw"] / out["persistence"]["mae_mw"]), 1)
    if "tso" in out and out["tso"]["hours"] < TSO_MIN_SHARE * out["hours"]:
        out["tso_note"] = f"TSO forecast on only {out['tso']['hours']} of {out['hours']} hours: not compared"
        out.pop("tso")
        out.pop("ours_on_tso_hours_mae_mw", None)
    if "tso" in out and "ours_on_tso_hours_mae_mw" in out:
        out["skill_vs_tso_pct"] = round(100 * (1 - out["ours_on_tso_hours_mae_mw"] / out["tso"]["mae_mw"]), 1)
    return out


COLS = ["actual_mw", "forecast_mw", "persistence_mw", "tso_mw", "installed_mw"]


def _sum_parts(frames: dict, parts: list[str]) -> pd.DataFrame:
    """Sum series over (run, time). A part that started later (e.g. Poland's first offshore farm in 2026) counts as
    zero before its first hour instead of cutting the total to its lifetime; hours missing inside a part's life drop out."""
    idx = frames[parts[0]].index
    for p in parts[1:]:
        idx = idx.union(frames[p].index)
    total = None
    for p in parts:
        f = frames[p][COLS].reindex(idx)
        first = frames[p].index.get_level_values("time").min()
        before = idx.get_level_values("time") < first
        f.loc[before, :] = 0.0
        total = f if total is None else total + f
    return total


def _totals(result: dict, out: Path, code: str, techs: list[str]) -> None:
    """Wind (onshore + offshore) and wind + solar totals: what moves the price."""
    frames = {}
    for t in techs:
        p = out / "backtest" / f"{code}_{t}.parquet"
        if p.exists():
            frames[t] = pd.read_parquet(p).set_index(["run", "time"])
    for name, parts in (("wind_total", [t for t in techs if t.startswith("wind")]), ("wind_solar_total", list(frames))):
        parts = [p for p in parts if p in frames]
        if len(parts) < 2:
            continue
        f = _sum_parts(frames, parts).reset_index()
        result["metrics"][name] = _metrics(f[f["forecast_mw"].notna() & f["actual_mw"].notna()])


def write_hindcast(out: Path, code: str, techs: list[str], model_version: str) -> None:
    """Our walk-forward forecasts for each delivery-day hour (no actuals: those are Energy-Charts' to publish)."""
    frames = {}
    for t in techs:
        p = out / "backtest" / f"{code}_{t}.parquet"
        if p.exists():
            f = pd.read_parquet(p)
            frames[t] = f.set_index(pd.DatetimeIndex(f["time"]))["forecast_mw"]
    if not frames:
        return
    df = pd.DataFrame(frames).sort_index()
    df = df[~df.index.duplicated()].dropna(how="all")
    hourly = {"time": [t.strftime("%Y-%m-%dT%H:%MZ") for t in df.index.tz_convert("UTC")]}
    for t in df.columns:
        hourly[f"{t}_mw"] = [None if pd.isna(v) else round(float(v)) for v in df[t]]
    (out / "hindcast").mkdir(parents=True, exist_ok=True)
    (out / "hindcast" / f"{code}.json").write_text(json.dumps({
        "zone": code, "kind": "hindcast", "model_version": model_version,
        "method": "walk-forward: each month forecast by a model fitted on earlier months only, from that day's archived "
                  "00Z weather runs, with installed capacity as known a month earlier; delivery-day hours only",
        "from": hourly["time"][0], "to": hourly["time"][-1], "hourly": hourly}, separators=(",", ":")))


def write_samples(raw: Path, out: Path) -> None:
    """Copy one small raw file of each kind for parser tests."""
    s = out / "samples"
    s.mkdir(parents=True, exist_ok=True)
    for pat in ("public_power_de_*.json", "installed_de.json", "tso_de_wind_onshore_*.json"):
        files = sorted(f for f in (raw / "DE").glob(pat) if not f.name.endswith(".meta.json"))
        if files:
            shutil.copy(files[-1], s / files[-1].name)
            meta = files[-1].with_name(files[-1].stem + ".meta.json")
            if meta.exists():
                shutil.copy(meta, s / meta.name)


def report(summary: dict) -> str:
    lines = ["# Zone wind and solar backtest", "", f"Model {summary['model_version']}, ECMWF IFS, ECMWF AIFS and NOAA GFS 00Z runs, "
             f"{summary['start']} to {summary['end']} (runs per model: {summary['days_used']}). Walk-forward by month, scored "
             "on the next local day. 'ours' is the blend (mean of the models' capacity factors). nMAE is mean absolute error "
             "as % of installed capacity; skill is the MAE cut vs the baseline. A series that does not beat persistence is "
             "not served. The TSO column needs the TSO to have published at least half the hours.", "",
             "| Zone | Series | Hours | ours nMAE % | IFS alone | AIFS alone | GFS alone | persistence nMAE % | TSO nMAE % "
             "| skill vs persistence % | skill vs TSO % |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for code, r in summary["zones"].items():
        if "error" in r:
            lines.append(f"| {code} | failed: {r['error'][:80]} | | | | | | |")
            continue
        for series, m in r["metrics"].items():
            if not m:
                continue
            keys = ("ours", "ours_ifs", "ours_aifs", "ours_gfs", "persistence", "tso")
            g = {k: m.get(k, {}).get("nmae_pct_of_capacity", "") for k in keys}
            label = f"{series} (not served)" if series in r.get("not_served", {}) else series
            lines.append(f"| {code} | {label} | {m['hours']} | {g['ours']} | {g['ours_ifs']} | {g['ours_aifs']} | {g['ours_gfs']} | "
                         f"{g['persistence']} | "
                         f"{g['tso']} | "
                         f"{m.get('skill_vs_persistence_pct', '')} | {m.get('skill_vs_tso_pct', '')} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    ap.add_argument("--start", default=os.environ.get("ZB_START", "2025-01-01"))
    ap.add_argument("--end", default=os.environ.get("ZB_END") or str((datetime.now(UTC) - pd.Timedelta(days=3)).date()))
    ap.add_argument("--zones", default=os.environ.get("ZB_ZONES", ",".join(ZONES)))
    ap.add_argument("--archive", default=os.environ.get("ZB_ARCHIVE", "archive"), help="one subfolder per model")
    ap.add_argument("--models", default=os.environ.get("ZB_MODELS", "ifs,aifs,gfs"))
    ap.add_argument("--raw", default=os.environ.get("ZB_RAW", "archive/raw"))
    ap.add_argument("--workers", type=int, default=int(os.environ.get("ZB_WORKERS", "8")))
    ap.add_argument("--budget-min", type=float, default=float(os.environ.get("ZB_BUDGET_MIN", "0")),
                    help="minutes per model for fetching new archive days (0 = no limit)")
    a = ap.parse_args(argv)
    out, archive, raw = Path(a.out), Path(a.archive), Path(a.raw)
    out.mkdir(parents=True, exist_ok=True)
    days = [str(d.date()) for d in pd.date_range(a.start, a.end, freq="D")]
    arcs, bad = {}, {}
    for model in a.models.split(","):
        status = build_archive(days, archive / model, a.workers, model, a.budget_min)
        bad[model] = {d: s for d, s in status.items() if not s.startswith(("cached", "fetched"))}
        print(f"archive {model}: {len(days) - len(bad[model])} of {len(days)} runs; {len(bad[model])} missing/failed", flush=True)
        arc = load_archive(days, archive / model)
        if arc["days"]:
            arcs[model] = arc
    summary = {"model_version": "zone-ws-1.0", "start": a.start, "end": a.end,
               "days_used": {m: len(v["days"]) for m, v in arcs.items()},
               "archive_missing": {m: len(v) for m, v in bad.items()}, "archive_missing_days": bad,
               "generated_at": datetime.now(UTC).isoformat(), "zones": {}}
    for code in a.zones.split(","):
        try:
            summary["zones"][code] = run_zone(ZONES[code], arcs, a.start, a.end, raw, out)
            print(f"{code}: {json.dumps(summary['zones'][code]['metrics'])[:600]}", flush=True)
        except Exception as exc:  # noqa: BLE001 - one zone failing never stops the others
            traceback.print_exc()
            summary["zones"][code] = {"error": repr(exc)}
        (out / "summary.json").write_text(json.dumps(summary, indent=1, default=str))
    write_samples(raw, out)
    (out / "report.md").write_text(report(summary))
    print(report(summary))
    return 0 if any("error" not in r for r in summary["zones"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
