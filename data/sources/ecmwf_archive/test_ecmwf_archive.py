from pathlib import Path

import numpy as np

from data.sources.ecmwf_archive import ARCHIVE_BOX, STEPS, parse_day

SAMPLE = Path(__file__).parents[1] / "ecmwf_open" / "samples" / "ifs_20261210T00_step24.grib2"


def test_parse_day_crops_and_deaccumulates_real_grib():
    raw = SAMPLE.read_bytes()  # a real global IFS step file; reused for two steps, so the GHI interval is zero
    d = parse_day({21: raw, 24: raw})
    assert list(d["steps"]) == [21, 24]
    assert d["lat"].max() <= ARCHIVE_BOX[1] and d["lat"].min() >= ARCHIVE_BOX[0]
    assert d["lon"].min() >= ARCHIVE_BOX[2] and d["lon"].max() <= ARCHIVE_BOX[3]
    assert np.allclose(np.diff(d["lon"]), 0.5)  # 0.25 deg sampled every second cell
    assert d["ws100"].shape == (2, len(d["lat"]), len(d["lon"])) and 0 < np.nanmean(d["ws100"]) < 30
    assert np.isnan(d["ghi_wm2"][0]).all() and np.allclose(d["ghi_wm2"][1], 0)


def test_steps_cover_next_local_day():
    assert STEPS[0] == 21 and STEPS[-1] == 48 and np.all(np.diff(STEPS) == 3)
