"""v0 state model used by the spike.

For each state and technology we turn the day-ahead weather forecast at
cluster points into a daily "proxy" (solar: GHI-hours; wind: a generic
turbine power curve on 100 m wind), then scale it by a factor fitted on the
last `window` days for which actuals were known when the forecast was issued.
The scale factor absorbs installed capacity, losses and curtailment, so no
capacity table is needed for the spike. Milestone 2 swaps the proxies for
plant-level pvlib/power-curve output weighted by real capacity.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def solar_proxy(ghi_hourly: pd.Series) -> pd.Series:
    """Daily sum of GHI in kWh/m2."""
    return ghi_hourly.clip(lower=0).resample("D").sum() / 1000.0


def wind_power_proxy(ws100_hourly: pd.Series, cut_in=3.0, rated=12.0, cut_out=25.0) -> pd.Series:
    """Daily capacity factor of a generic turbine: cubic between cut-in and rated."""
    v = ws100_hourly.astype(float)
    cf = ((v - cut_in) / (rated - cut_in)).clip(0, 1) ** 3
    cf = cf.where(v < cut_out, 0.0)
    return cf.resample("D").mean()


def rolling_calibrated_forecast(actual: pd.Series, proxy: pd.Series, window: int = 14, lag_days: int = 1) -> pd.Series:
    """forecast[d] = proxy[d] * median(actual/proxy over days d-lag-window+1 .. d-lag).

    lag_days=1 means actuals up to d-1 are known when forecasting day d.
    """
    ratio = (actual / proxy.replace(0, np.nan)).replace([np.inf, -np.inf], np.nan)
    k = ratio.shift(lag_days).rolling(window, min_periods=max(3, window // 2)).median()
    return proxy * k


def rolling_ols_forecast(actual: pd.Series, features: pd.DataFrame, window: int = 21, lag_days: int = 2,
                         min_obs: int = 10) -> pd.Series:
    """forecast[d] = a + b.x[d], with a, b fitted by least squares on days d-lag-window+1 .. d-lag.

    Used for wind, where a multiplicative scale explodes when the proxy is near
    zero (seen in the M1 dev window). Output is clipped at zero.
    """
    y = actual.astype(float).to_numpy()
    x = features.astype(float).to_numpy()
    out = np.full(len(y), np.nan)
    for i in range(len(y)):
        j = i - lag_days
        lo = j - window + 1
        if lo < 0 or np.isnan(x[i]).any():
            continue
        ys, xs = y[lo:j + 1], x[lo:j + 1]
        m = ~np.isnan(ys) & ~np.isnan(xs).any(axis=1)
        if m.sum() < min_obs:
            continue
        a = np.c_[np.ones(m.sum()), xs[m]]
        coef, *_ = np.linalg.lstsq(a, ys[m], rcond=None)
        out[i] = max(0.0, coef[0] + x[i] @ coef[1:])
    return pd.Series(out, index=actual.index)
