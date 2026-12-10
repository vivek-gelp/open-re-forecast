import numpy as np
import pandas as pd

from features.live_state import blend_models, daily_summary, model_blocks


def _pts():
    idx = pd.date_range("2026-12-11", periods=96, freq="15min", tz="Asia/Kolkata")
    ghi = pd.Series(np.clip(np.sin(np.linspace(-np.pi / 2, 3 * np.pi / 2, 96)), 0, None) * 800, index=idx)
    return [pd.DataFrame({"ghi_wm2": ghi, "ws100": 8.0}, index=idx)]


def test_model_and_blend():
    cap = {"solar": 1000.0, "wind": 500.0}
    a = model_blocks("IN-RJ", _pts(), _pts(), cap)
    b = a * 0.5
    bl = blend_models({"ifs": a, "gfs": b}, cap)
    assert (bl.solar_p10_mw <= bl.solar_p50_mw + 1e-9).all() and (bl.solar_p50_mw <= bl.solar_p90_mw + 1e-9).all()
    assert (bl.solar_p90_mw <= cap["solar"]).all()
    assert np.allclose(bl.solar_p50_mw, 0.75 * a.solar_mw)
    s = daily_summary(bl)
    assert int(s.blocks.iloc[0]) == 96 and s.solar_gwh.iloc[0] > 0
