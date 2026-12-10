from __future__ import annotations

import numpy as np
import pandas as pd


def nmae(actual, forecast) -> float:
    """Mean absolute error divided by mean actual (0.1 = 10%). NaN pairs dropped."""
    a, f = np.asarray(actual, float), np.asarray(forecast, float)
    m = ~(np.isnan(a) | np.isnan(f))
    if m.sum() == 0 or a[m].mean() == 0:
        return float("nan")
    return float(np.abs(a[m] - f[m]).mean() / a[m].mean())


def skill(model_err: float, baseline_err: float) -> float:
    """1 - model/baseline. 0.2 means 20% better than the baseline."""
    return float("nan") if not baseline_err else 1 - model_err / baseline_err


def score_table(df: pd.DataFrame, actual: str, forecasts: list[str], baseline: str) -> pd.DataFrame:
    rows = []
    base = nmae(df[actual], df[baseline])
    for f in forecasts:
        e = nmae(df[actual], df[f])
        rows.append({"forecast": f, "nmae": e, f"skill_vs_{baseline}": skill(e, base), "n_days": int(df[[actual, f]].dropna().shape[0])})
    return pd.DataFrame(rows)
