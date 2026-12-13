"""Live zone forecast: apply the trained zone models (models/<zone>.json) to one ECMWF IFS 00Z grid."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .model import HOURS, MODEL_VERSION, hourly_features, predict, sample_cells

MODELS_DIR = Path(__file__).resolve().parent / "models"
# same steps as the training archives (data/sources/ecmwf_archive, data/sources/gfs_archive)
STEPS = {"ifs": list(range(21, 49, 3)), "aifs": list(range(18, 49, 6)), "gfs": list(range(21, 49, 3))}


class NotA00ZRun(ValueError):
    pass


def load_models(models_dir: Path = MODELS_DIR) -> dict:
    return {p.stem: json.loads(p.read_text()) for p in sorted(Path(models_dir).glob("*.json"))}


def _grid_steps(grid: dict) -> tuple[pd.Timestamp, np.ndarray]:
    run = pd.Timestamp(float(grid["run"]), unit="s", tz="UTC")
    steps = np.rint((grid["valid_time"] - float(grid["run"])) / 3600).astype(int)
    return run, steps


def _model_cf(m: dict, grid: dict, steps_wanted: list[int], tech: str) -> tuple[pd.DatetimeIndex, np.ndarray]:
    run, steps = _grid_steps(grid)
    k = [int(np.where(steps == s)[0][0]) for s in steps_wanted]
    i, j = sample_cells(grid["lat"], grid["lon"], m["cell_lat"], m["cell_lon"])
    ws = grid["ws100"][k][:, i, j].astype("float64")
    gh = grid["ghi_wm2"][k][:, i, j].astype("float64")
    hourly = np.diff(steps).max() == 1 and np.diff(steps_wanted).min() > 1
    if hourly:  # live GFS grids are hourly (GHI per hour); training used the mean over the 3 h ending at each step
        span = steps_wanted[1] - steps_wanted[0]
        kk = [[int(np.where(steps == s - d)[0][0]) for d in range(span)] for s in steps_wanted]
        gh = np.stack([grid["ghi_wm2"][idx][:, i, j].astype("float64").mean(0) for idx in kk])
    times, wind, solar = hourly_features(run, np.array(steps_wanted), ws, gh, np.array(m["cell_lat"]), np.array(m["cell_lon"]))
    return times, predict(wind if tech.startswith("wind") else solar, m["weights"])


def _latest_00z(runs: dict) -> pd.Timestamp:
    """The newest 00Z run among the grids; a model whose grid is from another run (GFS 06Z, say) is left out."""
    zero = [r for r in runs.values() if r.hour == 0]
    if not zero:
        raise NotA00ZRun(f"zone models are trained on the 00Z run; got {', '.join(f'{k} {r:%H}Z' for k, r in runs.items())}")
    return max(zero)


def zone_forecast(model: dict, grids: dict) -> dict:
    """One zone: hourly MW per tech, the mean of the capacity factors of every weather model with a grid and weights."""
    runs = {name: _grid_steps(g)[0] for name, g in grids.items()}
    run = _latest_00z(runs)
    used = [name for name in grids if name in model["models"] and runs[name] == run]
    techs, cap, times, models_used = {}, {}, None, {}
    for tech in sorted({t for name in used for t in model["models"][name]["techs"]}):
        cfs = []
        for name in used:
            m = model["models"][name]["techs"].get(tech)
            if m is None:
                continue
            times, cf = _model_cf(m, grids[name], STEPS[name], tech)
            cfs.append(cf)
            cap[tech] = {"mw": m["installed_mw"], "as_of": m["installed_as_of"]}
            models_used.setdefault(tech, []).append(name)
        techs[tech] = np.round(np.mean(cfs, axis=0) * cap[tech]["mw"], 0)
    if not techs:
        raise ValueError("no weather model with weights for this zone")
    local_day = run.tz_convert(model["tz"]).normalize() + pd.Timedelta(days=1)
    series = {"time": [t.isoformat() for t in times]}
    for tech, v in techs.items():
        series[f"{tech}_mw"] = [float(x) for x in v]
    wind = [t for t in techs if t.startswith("wind")]
    if wind:
        series["wind_total_mw"] = [float(x) for x in sum(techs[t] for t in wind)]
    series["wind_solar_total_mw"] = [float(x) for x in sum(techs.values())]
    in_day = [t.tz_convert(model["tz"]).date() == local_day.date() for t in times]
    any_model = model["models"][used[0]]["techs"]
    return {
        "name": model["name"], "tz": model["tz"], "note": model.get("note", ""), "delivery_day": str(local_day.date()),
        "delivery_day_hours": int(sum(in_day)), "models_used": models_used, "installed_mw": cap,
        "backtest": model.get("backtest", {}),
        "trained": {t: {"from": m["trained_from"], "to": m["trained_to"], "hours": m["n_hours"]} for t, m in any_model.items()},
        "hourly": series, "in_delivery_day": in_day,
    }


def forecast_all(grids: dict, issued: pd.Timestamp, models: dict | None = None) -> dict:
    """grids: {"ifs": grid, "aifs": grid} (live-format Europe grids of the same 00Z run; either may be missing)."""
    models = load_models() if models is None else models
    if not grids:
        raise ValueError("no Europe grid")
    runs = {name: _grid_steps(g)[0] for name, g in grids.items()}
    run = _latest_00z(runs)
    trained = {name for m in models.values() for name in m.get("models", {})}
    zones, failed = {}, {}
    for code, m in models.items():
        try:
            zones[code] = zone_forecast(m, grids)
        except NotA00ZRun:
            raise
        except Exception as exc:  # noqa: BLE001 - one zone never stops the others
            failed[code] = repr(exc)[:300]
    return {
        "contract": "zone-forecast/v1", "model_version": MODEL_VERSION, "issue_time": pd.Timestamp(issued).isoformat(),
        "run": run.isoformat(), "hours_after_run": [HOURS.start, HOURS.stop],
        "models": sorted(k for k, r in runs.items() if r == run),
        "models_left_out": {k: f"{r:%Y-%m-%d %H}Z run" for k, r in runs.items() if r != run},
        # the backtest figures are for the full blend; an early issue made before every model's run is out is flagged
        "models_trained": sorted(trained),
        "partial_blend": not trained <= {k for k, r in runs.items() if r == run},
        "source": "ECMWF IFS and AIFS open data 0.25 deg, NOAA GFS 0.25 deg; 00Z run", "licence": "CC BY 4.0",
        "attribution": "Weather: ECMWF open data (CC BY 4.0), NOAA GFS (US public domain). Training and scoring actuals, "
                       "installed capacity: "
                       "Energy-Charts (Fraunhofer ISE), data CC BY 4.0.",
        "method": "Per zone, technology and weather model (ECMWF IFS, ECMWF AIFS, NOAA GFS), non-negative weights on 0.5 deg weather cells "
                  "(turbine curve on 100 m wind; clear-sky-shaped GHI) fitted on past 00Z forecasts against Energy-Charts "
                  "actuals as capacity factors; the models' capacity factors are averaged and multiplied by the latest "
                  "installed capacity. Hours are UTC starts; MW is the hour's mean.",
        "zones": zones, "zones_failed": failed,
    }
