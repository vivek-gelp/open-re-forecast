from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from features.day_ahead import wind_power_proxy  # noqa: F401  (same curve as the backtest, applied per block below)

MODEL_VERSION = "state-blend-0.2"
CAL = json.loads(Path(__file__).with_name("calibration.json").read_text())


def _turbine_cf(ws, cut_in=3.0, rated=12.0, cut_out=25.0):
    cf = ((ws - cut_in) / (rated - cut_in)).clip(0, 1) ** 3
    return cf.where(ws < cut_out, 0.0)


def factors(state: str, model: str) -> dict:
    ks = CAL["k"][state]
    return ks.get(model) or ks[CAL["model_fallback"].get(model, "ifs")]


def model_blocks(state: str, solar_points: list[pd.DataFrame], wind_points: list[pd.DataFrame], cap: dict,
                 model: str = "ifs") -> pd.DataFrame:
    """15-min solar and wind MW for one model. Inputs are layers.weather_points frames."""
    k = factors(state, model)
    ghi = pd.concat([p["ghi_wm2"] for p in solar_points], axis=1).mean(axis=1) / 1000.0
    cf = pd.concat([_turbine_cf(p["ws100"]) for p in wind_points], axis=1).mean(axis=1)
    solar = (k["solar"] * cap["solar"] * ghi).clip(upper=cap["solar"])
    wind = (k["wind"] * cap["wind"] * cf).clip(upper=cap["wind"])
    return pd.DataFrame({"solar_mw": solar, "wind_mw": wind})


def blend_models(per_model: dict[str, pd.DataFrame], cap: dict, weights: dict | None = None) -> pd.DataFrame:
    """Weighted mean across models per block, with p10/p90 from the calibration band widened by model spread."""
    out = {}
    for tech in ("solar", "wind"):
        f = pd.DataFrame({m: df[f"{tech}_mw"] for m, df in per_model.items()})
        w = pd.Series({m: (weights or {}).get(tech, {}).get(m, 1.0) for m in f.columns})
        wf = f.notna().mul(w, axis=1)
        p50 = (f.fillna(0) * wf).sum(axis=1) / wf.sum(axis=1).replace(0, np.nan)
        band = CAL["band"][tech]
        p10 = np.minimum(p50 * (1 - band), f.min(axis=1))
        p90 = np.minimum(np.maximum(p50 * (1 + band), f.max(axis=1)), cap[tech])
        out[f"{tech}_p10_mw"], out[f"{tech}_p50_mw"], out[f"{tech}_p90_mw"] = p10.clip(lower=0), p50, p90
        out[f"{tech}_models_n"] = f.notna().sum(axis=1)
        for m in f.columns:
            out[f"{tech}_{m}_mw"] = f[m]
    df = pd.DataFrame(out)
    df["re_p50_mw"] = df.solar_p50_mw + df.wind_p50_mw
    return df


def daily_summary(blocks: pd.DataFrame) -> pd.DataFrame:
    d = blocks.copy()
    d["day"] = d.index.date
    g = d.groupby("day")
    out = pd.DataFrame({
        "blocks": g.size(),
        "solar_gwh": g.solar_p50_mw.sum() * 0.25 / 1000,
        "wind_gwh": g.wind_p50_mw.sum() * 0.25 / 1000,
        "solar_peak_mw": g.solar_p50_mw.max(),
        "wind_evening_mw": d.between_time("18:00", "21:45").groupby("day").wind_p50_mw.mean(),
    })
    out["re_gwh"] = out.solar_gwh + out.wind_gwh
    return out.round(2)
