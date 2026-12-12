"""Live zone forecast: apply the trained zone models (models/<zone>.json) to one ECMWF IFS 00Z grid."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .model import HOURS, MODEL_VERSION, hourly_features, predict, sample_cells

MODELS_DIR = Path(__file__).resolve().parent / "models"
STEPS = list(range(21, 49, 3))


class NotA00ZRun(ValueError):
    pass


def load_models(models_dir: Path = MODELS_DIR) -> dict:
    return {p.stem: json.loads(p.read_text()) for p in sorted(Path(models_dir).glob("*.json"))}


def _grid_steps(grid: dict) -> tuple[pd.Timestamp, np.ndarray]:
    run = pd.Timestamp(float(grid["run"]), unit="s", tz="UTC")
    steps = np.rint((grid["valid_time"] - float(grid["run"])) / 3600).astype(int)
    return run, steps


def zone_forecast(model: dict, grid: dict) -> dict:
    """One zone: hourly MW per tech for the hours the 00Z run covers (steps 21-48) and the next local day."""
    run, steps = _grid_steps(grid)
    if run.hour != 0:
        raise NotA00ZRun(f"zone models are trained on the 00Z run; got {run:%H}Z")
    k = [int(np.where(steps == s)[0][0]) for s in STEPS]
    techs, times = {}, None
    for tech, m in model["techs"].items():
        i, j = sample_cells(grid["lat"], grid["lon"], m["cell_lat"], m["cell_lon"])
        ws = grid["ws100"][k][:, i, j].astype("float64")
        gh = grid["ghi_wm2"][k][:, i, j].astype("float64")
        times, wind, solar = hourly_features(run, np.array(STEPS), ws, gh, np.array(m["cell_lat"]), np.array(m["cell_lon"]))
        X = wind if tech.startswith("wind") else solar
        techs[tech] = np.round(predict(X, m["weights"]) * m["installed_mw"], 0)
    local_day = (run.tz_convert(model["tz"]).normalize() + pd.Timedelta(days=1))
    series = {"time": [t.isoformat() for t in times]}
    for tech, v in techs.items():
        series[f"{tech}_mw"] = [float(x) for x in v]
    wind = [t for t in techs if t.startswith("wind")]
    if wind:
        series["wind_total_mw"] = [float(x) for x in sum(techs[t] for t in wind)]
    series["wind_solar_total_mw"] = [float(x) for x in sum(techs.values())]
    in_day = [t.tz_convert(model["tz"]).date() == local_day.date() for t in times]
    return {
        "name": model["name"], "tz": model["tz"], "note": model.get("note", ""), "delivery_day": str(local_day.date()),
        "delivery_day_hours": int(sum(in_day)),
        "installed_mw": {t: {"mw": m["installed_mw"], "as_of": m["installed_as_of"]} for t, m in model["techs"].items()},
        "backtest": {t: m.get("backtest", {}) for t, m in model["techs"].items()},
        "trained": {t: {"from": m["trained_from"], "to": m["trained_to"], "hours": m["n_hours"]} for t, m in model["techs"].items()},
        "hourly": series,
        "in_delivery_day": in_day,
    }


def forecast_all(grid: dict, issued: pd.Timestamp, models: dict | None = None) -> dict:
    models = load_models() if models is None else models
    run, _ = _grid_steps(grid)
    zones, failed = {}, {}
    for code, m in models.items():
        try:
            zones[code] = zone_forecast(m, grid)
        except NotA00ZRun:
            raise
        except Exception as exc:  # noqa: BLE001 - one zone never stops the others
            failed[code] = repr(exc)[:300]
    return {
        "contract": "zone-forecast/v1", "model_version": MODEL_VERSION, "issue_time": pd.Timestamp(issued).isoformat(),
        "run": run.isoformat(), "hours_after_run": [HOURS.start, HOURS.stop],
        "source": "ECMWF IFS open data 0.25 deg, 00Z run", "licence": "CC BY 4.0",
        "attribution": "Weather: ECMWF open data (CC BY 4.0). Training and scoring actuals, installed capacity: "
                       "Energy-Charts (Fraunhofer ISE), data CC BY 4.0.",
        "method": "Per zone and technology, non-negative weights on 0.5 deg weather cells (turbine curve on 100 m wind; "
                  "clear-sky-shaped GHI) fitted on past ECMWF 00Z forecasts against Energy-Charts actuals as capacity "
                  "factors, times the latest installed capacity. Hours are UTC starts; MW is the hour's mean.",
        "zones": zones, "zones_failed": failed,
    }
