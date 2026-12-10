import numpy as np
import pandas as pd

from features.day_ahead import (
    rolling_calibrated_forecast,
    rolling_ols_forecast,
    solar_proxy,
    wind_power_proxy,
)


def test_solar_proxy_daily_sum():
    idx = pd.date_range("2026-06-01", periods=48, freq="h")
    s = pd.Series(500.0, index=idx)
    out = solar_proxy(s)
    assert list(out.values) == [12.0, 12.0]


def test_wind_proxy_bounds():
    idx = pd.date_range("2026-06-01", periods=24, freq="h")
    assert wind_power_proxy(pd.Series(2.0, index=idx)).iloc[0] == 0
    assert wind_power_proxy(pd.Series(15.0, index=idx)).iloc[0] == 1
    assert wind_power_proxy(pd.Series(30.0, index=idx)).iloc[0] == 0


def test_calibration_recovers_constant_scale():
    idx = pd.date_range("2026-06-01", periods=40, freq="D")
    proxy = pd.Series(np.linspace(4, 7, 40), index=idx)
    actual = proxy * 3.0
    f = rolling_calibrated_forecast(actual, proxy, window=7)
    assert np.allclose(f.dropna(), actual[f.notna()])
    assert f.iloc[:3].isna().all()  # no look-ahead: needs past days first


def test_ols_recovers_affine_and_has_no_lookahead():
    idx = pd.date_range("2026-06-01", periods=40, freq="D")
    x = pd.Series(np.sin(np.arange(40)) + 2, index=idx)
    y = 5 + 3 * x
    f = rolling_ols_forecast(y, x.to_frame(), window=12, lag_days=2)
    assert f.iloc[:13].isna().all()
    assert np.allclose(f.dropna(), y[f.notna()])


def test_ols_clips_at_zero():
    idx = pd.date_range("2026-06-01", periods=30, freq="D")
    x = pd.Series(np.arange(30.0), index=idx)
    y = x - 25
    y.iloc[-1] = 0
    f = rolling_ols_forecast(y, x.to_frame(), window=12, lag_days=2)
    assert (f.dropna() >= 0).all()
