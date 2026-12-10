"""Live daily demand from forecast temperatures at load centres (unanchored model)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .model import design_matrix, predict

COEF = json.loads(Path(__file__).with_name("coefficients.json").read_text())


def daily_demand(state: str, t2m_frames: list[pd.Series]) -> pd.DataFrame:
    """t2m_frames: 15-min 2 m temperature (C) per load centre, IST index. Rain is unknown here and set to 0."""
    t = pd.concat(t2m_frames, axis=1).mean(axis=1)
    day = t.groupby(t.index.date)
    full = day.count() >= 90
    tmax, tmean = day.max()[full], day.mean()[full]
    idx = pd.DatetimeIndex(pd.to_datetime(tmax.index))
    x = design_matrix(idx, tmax.to_numpy(), np.clip(tmean.to_numpy() - 24, 0, None), np.zeros(len(idx)))
    out = pd.DataFrame(index=tmax.index)
    out["demand_gwh"] = predict(x, pd.Series(COEF["coef"][f"{state}:dem_energy_met_gwh"])).to_numpy()
    out["peak_demand_mw"] = predict(x, pd.Series(COEF["coef"][f"{state}:dem_max_demand_mw"])).to_numpy()
    out["tmax_c"] = tmax.to_numpy()
    return out
