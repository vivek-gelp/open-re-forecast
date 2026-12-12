import numpy as np
import pandas as pd

from services.jobs.zone_backtest.run import _installed_hourly, _metrics, report


def test_installed_capacity_lagged_one_month():
    inst = pd.Series([1000.0, 1100.0, 1200.0], index=pd.to_datetime(["2026-01-01", "2026-02-01", "2026-03-01"], utc=True))
    t = pd.DatetimeIndex(["2026-02-15", "2026-03-15"], tz="UTC")
    assert list(_installed_hourly(inst, t, 0, 0)) == [1100.0, 1200.0]
    assert list(_installed_hourly(inst, t, 0, 1)) == [1000.0, 1100.0]  # what was known a month before
    assert list(_installed_hourly(None, t, 500.0, 1)) == [500.0, 500.0]


def test_metrics_and_report():
    n = 48
    f = pd.DataFrame({"time": pd.date_range("2026-01-01", periods=n, freq="h", tz="UTC"), "actual_mw": np.full(n, 100.0),
                      "forecast_mw": np.full(n, 110.0), "persistence_mw": np.full(n, 140.0), "tso_mw": np.full(n, 120.0),
                      "installed_mw": np.full(n, 1000.0)})
    m = _metrics(f)
    assert m["ours"]["mae_mw"] == 10 and m["ours"]["nmae_pct_of_capacity"] == 1.0 and m["ours"]["bias_mw"] == 10
    assert m["skill_vs_persistence_pct"] == 75.0 and m["skill_vs_tso_pct"] == 50.0
    text = report({"model_version": "zone-ws-1.0", "start": "a", "end": "b", "days_used": 2,
                   "zones": {"DE": {"metrics": {"wind_onshore": m}}, "XX": {"error": "boom"}}})
    assert "| DE | wind_onshore | 48 | 1.0 | 4.0 | 2.0 | 75.0 | 50.0 |" in text and "| XX | failed: boom" in text
