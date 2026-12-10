import numpy as np
import pandas as pd

from layers.weather_points import to_15min


def _frame(interval_h, k=0.8):
    t = pd.date_range("2026-03-20 00:00", periods=int(48 / interval_h) + 1, freq=f"{interval_h}h", tz="UTC")
    return pd.DataFrame({"interval_h": [np.nan] + [interval_h] * (len(t) - 1), "ghi_wm2": [np.nan] + [0.0] * (len(t) - 1),
                         "ws100": np.linspace(4, 10, len(t)), "t2m_c": 30.0}, index=t)


def test_shape_and_clear_sky_index():
    df = _frame(6)
    out15 = to_15min(df, 27.0, 72.0)
    assert str(out15.index.tz) == "Asia/Kolkata"
    assert (out15.index[1] - out15.index[0]) == pd.Timedelta(minutes=15)
    # night-only zero radiation gives zero everywhere
    assert out15.ghi_wm2.max() == 0


def test_interval_mean_preserved():
    df = _frame(3)
    full = to_15min(df.assign(ghi_wm2=np.nan, interval_h=np.nan), 27.0, 72.0)
    cs = full["ghi_clearsky_wm2"]
    # set each 3 h mean to 0.7 x clear sky mean
    for t_end in df.index[1:]:
        m = (cs.index.tz_convert("UTC") >= t_end - pd.Timedelta(hours=3)) & (cs.index.tz_convert("UTC") < t_end)
        df.loc[t_end, "ghi_wm2"] = 0.7 * cs[m].mean()
        df.loc[t_end, "interval_h"] = 3
    out = to_15min(df, 27.0, 72.0)
    day = out.ghi_clearsky_wm2 > 50
    assert np.allclose(out.ghi_wm2[day] / out.ghi_clearsky_wm2[day], 0.7, atol=1e-6)
    assert out.ws100.notna().sum() > 0
