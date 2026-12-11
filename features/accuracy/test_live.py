import json
from datetime import date
from pathlib import Path

import pandas as pd

from features.accuracy import daily_scores, forecast_table, pick

S = Path(__file__).parent / "samples"
REAL = json.loads((S / "forecast_20261210T1637Z.json").read_text())


def _shifted(issue, solar_rj):
    f = json.loads(json.dumps(REAL))
    f["issue_time"] = issue
    f["states"]["IN-RJ"]["days"][0]["solar_gwh"] = solar_rj
    return f


def test_pick_takes_newest_before_cutoff():
    # real forecast issued 10 Dec 22:07 IST; a later one issued 11 Dec 08:00 IST is too late for 11 Dec day-ahead
    late = _shifted("2026-12-11T02:30:00+00:00", 999.0)
    fc = forecast_table([REAL, late])
    da = pick(fc, "day_ahead")
    rj11 = da[(da.state_code == "IN-RJ") & (da.date == date(2026, 12, 11))].iloc[0]
    assert rj11.solar_gwh == 135.0
    d2 = pick(fc, "d_plus_2")
    assert set(d2.date) == {date(2026, 12, 12)}  # issued on 10 Dec, so D+2 only for 12 Dec


def test_stale_forecast_is_not_day_ahead():
    old = _shifted("2026-12-08T10:00:00+00:00", 1.0)  # issued 8 Dec IST
    da = pick(forecast_table([old]), "day_ahead")
    assert da.empty  # its 11 Dec value is neither day-ahead nor D+2 for 11 Dec


def test_scores_real_forecast_against_truth_with_persistence():
    common = {"state_code": "IN-RJ", "solar_mu": 150.0, "wind_mu": 5.0, "source_id": "cea_daily_re", "basis": "geographic"}
    truth = pd.DataFrame([{**common, "date": date(2026, 12, 9)}, {**common, "date": date(2026, 12, 11)}])
    out = daily_scores([REAL], truth)
    (day,) = [d for d in out["days"] if d["horizon"] == "day_ahead"]
    assert (day["solar_fc"], day["solar_actual"], day["solar_persist"]) == (135.0, 150.0, 150.0)
    s = {(r["tech"]): r for r in out["summary"] if r["horizon"] == "day_ahead"}
    assert s["solar"]["nmae"] == 0.1 and s["solar"]["nmae_persistence"] == 0.0
    assert s["re"]["n_days"] == 1 and day["truth_source"] == "cea_daily_re"


def test_missing_truth_is_left_out_not_zero():
    out = daily_scores([REAL], pd.DataFrame(columns=["state_code", "date", "solar_mu", "wind_mu", "source_id", "basis"]))
    assert out == {"days": [], "summary": []}
