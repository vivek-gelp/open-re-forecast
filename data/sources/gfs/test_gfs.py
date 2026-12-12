from pathlib import Path

import pandas as pd

from data.sources.gfs import parse_step_file
from data.sources.gfs.fetch import to_series

SAMPLE = Path(__file__).with_name("samples") / "gfs_20261210T06_f024_india.grib2"


def test_parse_real_sample():
    v = parse_step_file(SAMPLE, [(27.53, 71.92)])[(27.53, 71.92)]
    assert 250 < v["t2m"] < 320 and 0 <= v["sdswrf"] < 1200 and abs(v["u100"]) < 60


def test_deaverage():
    p = (0.0, 0.0)
    # 6-h running averages: hours 1..6 with hourly means 0,100,200,300,400,500 -> running avgs
    hourly = [0, 100, 200, 300, 400, 500]
    per = {0: {p: {"sdswrf": 0.0}}}
    for h in range(1, 7):
        per[h] = {p: {"sdswrf": sum(hourly[:h]) / h}}
    s = to_series(per, pd.Timestamp("2026-01-01", tz="UTC"), [p])[p]
    assert [round(x) for x in s.ghi_wm2.iloc[1:]] == hourly


def test_region_bbox_and_url():
    from datetime import UTC, datetime

    from data.sources.gfs.fetch import _bbox, _url

    assert _bbox("in")["leftlon"] == 66
    eu = _bbox("eu")
    assert eu == {"toplat": 73.0, "leftlon": -13.0, "rightlon": 36.0, "bottomlat": 33.0}
    u = _url(datetime(2026, 12, 10, 6, tzinfo=UTC), 24, "eu")
    assert "leftlon=-13.0" in u and "gfs.t06z.pgrb2.0p25.f024" in u
