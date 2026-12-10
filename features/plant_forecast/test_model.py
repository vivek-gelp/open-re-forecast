import numpy as np
import pandas as pd

from features.plant_forecast import plant_forecast


def _grid(k=0.8):
    t = pd.date_range("2026-12-11 00:00", "2026-12-14 00:00", freq="3h", tz="UTC")
    lat, lon = np.array([27.5, 27.75], "float32"), np.array([71.75, 72.0], "float32")
    from layers.weather_points.blocks import _clearsky

    cs = _clearsky(27.6, 71.9, pd.date_range(t[0], t[-1], freq="15min"))
    ghi = np.array([np.nan] + [k * cs[(cs.index > a) & (cs.index <= b)].mean() for a, b in zip(t[:-1], t[1:], strict=True)])
    shape = (len(t), 2, 2)
    return {"lat": lat, "lon": lon, "valid_time": np.array([x.timestamp() for x in t]),
            "interval_h": np.array([np.nan] + [3.0] * (len(t) - 1)),
            "ghi_wm2": np.broadcast_to(ghi[:, None, None], shape).astype("float16"), "ws100": np.full(shape, 5, "float16"),
            "t2m_c": np.full(shape, 25, "float16")}


def test_contract_checks():
    out = plant_forecast({"ifs": _grid(0.8), "gfs": _grid(0.6)}, 27.6, 71.9, 50000, 65000, 25, 180, "fixed",
                         "2026-12-12", "2026-12-12", pd.Timestamp("2026-12-11T03:30Z"))
    b = out["blocks"]
    assert out["contract"] == "plant-forecast/v1" and len(b) == 96
    assert all(x["p10_mw"] <= x["p50_mw"] <= x["p90_mw"] <= 50 * 1.05 for x in b)
    assert max(x["p50_mw"] for x in b) > 20
    assert out["issue_time"] < b[0]["start"]


def test_tracker_runs():
    out = plant_forecast({"ifs": _grid()}, 27.6, 71.9, 50000, 65000, 0, 180, "single_axis", "2026-12-12", "2026-12-12",
                         pd.Timestamp("2026-12-11T03:30Z"))
    assert len(out["blocks"]) == 96
