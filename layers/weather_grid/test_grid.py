from pathlib import Path

import numpy as np
import pandas as pd

from data.sources._grib import crop, open_fields
from layers.weather_grid import build_grid, load_grid, sample_series

SAMPLE = Path(__file__).parents[2] / "data/sources/ecmwf_open/samples/ifs_20261210T00_step24.grib2"


def test_build_and_sample(tmp_path):
    ds = crop(open_fields(SAMPLE))
    ds3 = ds.copy()
    ds3["ssrd"] = ds["ssrd"] + 3 * 3600 * 100.0
    per = {24: ds, 27: ds3}
    p = build_grid(per, pd.Timestamp("2026-12-10", tz="UTC"), "ecmwf", tmp_path / "ifs.npz")
    g = load_grid(p)
    assert g["ghi_wm2"].shape[0] == 2 and 6 <= g["lat"].min() and g["lat"].max() <= 37
    s = sample_series(g, 27.53, 71.92)
    assert abs(s.ghi_wm2.iloc[1] - 100) < 1 and np.isnan(s.ghi_wm2.iloc[0])
    assert 0 < s.ws100.iloc[0] < 60


GFS_SAMPLE = Path(__file__).parents[2] / "data/sources/gfs/samples/gfs_20261210T06_f024_india.grib2"


def test_gfs_step0_without_radiation(tmp_path):
    # GFS analysis (f000) has no DSWRF; the grid must still build (live run 48580014627 failed here)
    ds = crop(open_fields(GFS_SAMPLE), stride=2)
    per = {0: ds.drop_vars("sdswrf"), 3: ds}
    g = load_grid(build_grid(per, pd.Timestamp("2026-12-10T06", tz="UTC"), "gfs", tmp_path / "gfs.npz"))
    assert g["ghi_wm2"].shape[0] == 2 and np.isnan(g["ghi_wm2"][0]).all()
