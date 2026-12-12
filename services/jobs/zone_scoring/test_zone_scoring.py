import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from services.jobs.zone_scoring import score_day, summarise

SAMPLE = Path(__file__).parents[3] / "apps" / "web" / "samples" / "zones_synthetic.json"


def _zone():
    return json.loads(SAMPLE.read_text())["zones"]["DE"]


def test_score_day_against_actuals_persistence_and_tso():
    z = _zone()
    t = pd.DatetimeIndex(z["hourly"]["time"])
    idx = pd.date_range(t[0] - pd.Timedelta(days=3), t[-1], freq="h")
    fc = pd.Series(z["hourly"]["wind_onshore_mw"], index=t)
    actual = pd.DataFrame({"wind_onshore": (fc + 600).reindex(idx).fillna(1000.0), "solar": pd.Series(0.0, index=idx)})
    actual.loc[t, "solar"] = z["hourly"]["solar_mw"]
    tso = {"wind_onshore": (fc + 1200).reindex(idx), "solar": actual["solar"] * 1.0}
    rows = {r["series"]: r for r in score_day(z, actual, tso, actual)}
    w = rows["wind_onshore"]
    assert w["hours"] == 24 and w["mae_mw"] == 600 and w["bias_mw"] == -600 and w["tso_mae_mw"] == 600
    assert w["ours_mae_on_tso_hours_mw"] == 600
    assert rows["solar"]["mae_mw"] == 0
    assert rows["wind_solar_total"]["mae_mw"] == 600 and rows["wind_total"]["mae_mw"] == 600  # no offshore here


def test_incomplete_actuals_are_not_scored():
    z = _zone()
    t = pd.DatetimeIndex(z["hourly"]["time"])
    actual = pd.DataFrame({"wind_onshore": pd.Series(1000.0, index=t[:10])})
    assert score_day(z, actual, {}, actual) == []


def test_summary_rolls_windows_and_skill():
    rows = [{"day": f"2026-12-{d:02d}", "series": "wind_onshore", "installed_mw": 1000, "mae_mw": 50.0, "bias_mw": 5.0,
             "tso_mae_mw": 100.0, "ours_mae_on_tso_hours_mw": 50.0} for d in range(1, 11)]
    s = summarise({"DE": rows}, datetime(2026, 12, 12, tzinfo=UTC))
    by = {(r["window_days"]): r for r in s["summary"]}
    assert by[7]["n_days"] == 7 and by[30]["n_days"] == 10
    assert by[7]["nmae_pct_of_capacity"] == 5.0 and by[7]["skill_vs_tso_pct"] == 50.0
    assert np.isfinite(by[30]["bias_mw"]) and s["contract"] == "zone-scores/v1"
