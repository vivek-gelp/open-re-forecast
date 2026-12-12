from pathlib import Path

import numpy as np

from data.sources.gfs_archive import STEPS, deaverage, parse_idx

SAMPLE = Path(__file__).parent / "samples" / "gfs.t00z.pgrb2.0p25.f024.idx.excerpt"  # lines 650-700 of the real file


def test_parse_idx_finds_byte_ranges_of_the_three_fields():
    parts = parse_idx(SAMPLE.read_text())
    assert [(v, lv) for _, _, v, lv in parts] == [("DSWRF", "surface"), ("UGRD", "100 m above ground"), ("VGRD", "100 m above ground")]
    dswrf = parts[0]
    assert dswrf[0] == 468305315 and dswrf[1] == 469279338 - 1  # ends where the next message starts


def test_deaverage_6h_running_means_into_3h_means():
    # truth: constant 100 W/m2 in (18,21], 300 in (21,24], 500 in (24,27], 700 in (27,30]
    avg = {21: 100.0, 24: (100 + 300) / 2, 27: 500.0, 30: (500 + 700) / 2}
    steps = [21, 24, 27, 30]
    out = deaverage(steps, [np.array([avg[s]]) for s in steps])
    assert np.allclose(out[:, 0], [100, 300, 500, 700])
    assert STEPS[0] == 21 and STEPS[-1] == 48
