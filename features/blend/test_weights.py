import numpy as np
import pandas as pd

from features.blend import equal_blend, inverse_error_blend


def _frame():
    idx = pd.date_range("2026-01-01", periods=40, freq="D")
    actual = pd.Series(100.0 + np.arange(40), index=idx)
    good = actual + 1.0
    bad = actual + 20.0
    return actual, pd.DataFrame({"good": good, "bad": bad})


def test_equal_blend():
    _, f = _frame()
    assert equal_blend(f).iloc[0] == f.iloc[0].mean()


def test_inverse_error_prefers_better_model():
    actual, f = _frame()
    b, w = inverse_error_blend(actual, f, window=7, lag_days=2)
    assert w["good"].iloc[-1] > 0.99
    assert abs(b.iloc[-1] - f["good"].iloc[-1]) < 0.1


def test_no_lookahead_and_missing_model():
    actual, f = _frame()
    f.loc[f.index[-1], "good"] = np.nan
    b, w = inverse_error_blend(actual, f, window=7, lag_days=2)
    assert b.iloc[-1] == f["bad"].iloc[-1]
    assert np.allclose(w.iloc[0].values, [0.5, 0.5])
