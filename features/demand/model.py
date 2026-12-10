"""Daily demand model: least squares on log demand.

Features: weekday, two annual harmonics, linear trend (years since 2019),
daily max temperature, cooling degrees above 24 C, rain, and optionally
the demand known at issue time (lag_days back) as an anchor. The unanchored
variant needs no recent actuals, so it still runs when live actuals are
unavailable; the anchored one is used whenever they exist.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

T0 = pd.Timestamp("2019-01-01")


def design_matrix(dates: pd.DatetimeIndex, tmax, cdd, rain, anchor=None) -> pd.DataFrame:
    d = pd.DatetimeIndex(dates)
    doy = d.dayofyear.to_numpy() / 365.25 * 2 * np.pi
    x = pd.DataFrame(index=d)
    x["const"] = 1.0
    for k in range(1, 7):
        x[f"dow{k}"] = (d.dayofweek == k).astype(float)
    for h in (1, 2):
        x[f"sin{h}"], x[f"cos{h}"] = np.sin(h * doy), np.cos(h * doy)
    x["trend"] = (d - T0).days.to_numpy() / 365.25
    x["tmax"], x["cdd"], x["rain"] = np.asarray(tmax, float), np.asarray(cdd, float), np.log1p(np.asarray(rain, float))
    if anchor is not None:
        x["log_anchor"] = np.log(np.asarray(anchor, float))
    return x


def fit(x: pd.DataFrame, y: pd.Series, ridge: float = 1e-3) -> pd.Series:
    m = x.notna().all(axis=1) & y.notna() & (y > 0)
    a, b = x[m].to_numpy(), np.log(y[m].to_numpy())
    reg = ridge * np.eye(a.shape[1])
    reg[0, 0] = 0
    coef = np.linalg.solve(a.T @ a + reg, a.T @ b)
    return pd.Series(coef, index=x.columns)


def predict(x: pd.DataFrame, coef: pd.Series) -> pd.Series:
    return np.exp(x[coef.index] @ coef)
