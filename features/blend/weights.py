"""Model blending.

inverse_error_blend: weight of model m on day d is proportional to
1 / MAE_m^power, with MAE over the `window` days ending `lag_days` before d
(only actuals known at issue time). Models with no forecast on day d are
dropped for that day and the rest renormalised. Falls back to an equal blend
until enough history exists.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def equal_blend(forecasts: pd.DataFrame) -> pd.Series:
    return forecasts.mean(axis=1, skipna=True)


def inverse_error_blend(actual: pd.Series, forecasts: pd.DataFrame, window: int = 21, lag_days: int = 2,
                        power: float = 2.0, min_obs: int = 7) -> tuple[pd.Series, pd.DataFrame]:
    err = forecasts.sub(actual, axis=0).abs()
    mae = err.shift(lag_days).rolling(window, min_periods=min_obs).mean()
    w = 1.0 / mae.clip(lower=1e-9) ** power
    w = w.where(forecasts.notna())
    no_hist = w.isna().all(axis=1)
    w.loc[no_hist] = forecasts.loc[no_hist].notna().astype(float)
    w = w.div(w.sum(axis=1).replace(0, np.nan), axis=0)
    blended = (forecasts.fillna(0) * w.fillna(0)).sum(axis=1).where(w.notna().any(axis=1))
    return blended, w
