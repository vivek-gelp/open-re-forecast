import numpy as np
import pandas as pd

from features.demand import design_matrix, fit, predict


def test_recovers_temperature_effect():
    d = pd.date_range("2022-01-01", "2024-12-31", freq="D")
    rng = np.random.default_rng(0)
    tmax = 30 + 8 * np.sin(d.dayofyear / 365 * 2 * np.pi) + rng.normal(0, 2, len(d))
    cdd = np.clip(tmax - 24, 0, None)
    y = pd.Series(np.exp(5 + 0.01 * tmax + 0.02 * (d.dayofweek == 6)), index=d)
    x = design_matrix(d, tmax, cdd, np.zeros(len(d)))
    c = fit(x, y)
    p = predict(x, c)
    assert np.abs(p / y - 1).max() < 0.01
