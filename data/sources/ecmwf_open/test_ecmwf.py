from pathlib import Path

import pandas as pd

from data.sources.ecmwf_open import parse_step_file
from data.sources.ecmwf_open.fetch import to_series

SAMPLE = Path(__file__).with_name("samples") / "ifs_20261210T00_step24.grib2"


def test_parse_real_sample():
    r = parse_step_file(SAMPLE, [(27.53, 71.92)])
    v = r["values"][(27.53, 71.92)]
    assert r["step_h"] == 24
    assert 250 < v["t2m"] < 320 and v["ssrd"] > 1e6


def test_deaccumulate():
    p = (0.0, 0.0)
    per = {0: {p: {"ssrd": 0.0, "u100": 3, "v100": 4, "t2m": 300}}, 3: {p: {"ssrd": 3 * 3600 * 200.0, "u100": 3, "v100": 4, "t2m": 300}}}
    s = to_series(per, pd.Timestamp("2026-01-01", tz="UTC"), [p])[p]
    assert s.ghi_wm2.iloc[1] == 200 and s.ws100.iloc[1] == 5 and s.interval_h.iloc[1] == 3


def test_grid_collects_every_region_from_one_global_file():
    grid = {}
    parse_step_file(SAMPLE, [(27.53, 71.92)], grid, 24)
    assert set(grid) == {"in", "eu"}
    eu = grid["eu"][24]
    assert float(eu.longitude.min()) == -12.0 and float(eu.longitude.max()) == 35.0
    berlin = eu.sel(latitude=52.5, longitude=13.5, method="nearest")
    assert 240 < float(berlin["t2m"]) < 300  # December in Berlin, kelvin
    ind = grid["in"][24]
    assert float(ind.longitude.min()) == 68.0 and float(ind.latitude.max()) == 37.0
