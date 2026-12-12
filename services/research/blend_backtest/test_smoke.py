import numpy as np
import pandas as pd

from layers.state_points import POINTS
from services.research.blend_backtest import run as job


def test_run_window_smoke():
    idx = pd.date_range("2024-12-01", "2025-11-18", freq="D")
    rng = np.random.default_rng(0)
    panel = pd.DataFrame({"entity": "RJ", "date": idx, "solar": 150 + rng.normal(0, 10, len(idx)),
                          "wind": 20 + rng.normal(0, 5, len(idx)).clip(-15)})
    cols = {"state": "entity", "date": "date", "solar": "solar", "wind": "wind"}
    hours = pd.date_range("2024-12-01", "2025-11-18 23:00", freq="h")
    wx = {}
    for m in ("ifs", "gfs"):
        for tech in ("solar", "wind"):
            for la, lo in POINTS["IN-RJ"][tech]:
                wx[(m, la, lo)] = pd.DataFrame({"shortwave_radiation": 400 + rng.normal(0, 50, len(hours)),
                                                "wind_speed_100m": 7 + rng.normal(0, 2, len(hours))}, index=hours)
    sc, d, w = job.run_window(panel, cols, wx, ["gfs", "ifs"], "IN-RJ", "2025-01-01", "2025-03-31")
    assert {"blend", "equal", "ifs", "gfs"} <= set(sc.forecast)
    assert sc[sc.tech == "re"]["nmae"].notna().all()
