import numpy as np
import pandas as pd

from features.nowcast import blend_weight, clear_sky_index, persistence_nowcast, ramp_events


def test_persistence_shifts_k():
    idx = pd.date_range("2026-01-01 06:00", periods=8, freq="15min")
    cs = pd.Series(np.full(8, 800.0), index=idx)
    ghi = pd.Series([400, 400, 800, 800, 800, 800, 800, 800.0], index=idx)
    k = clear_sky_index(ghi, cs)
    f = persistence_nowcast(k, cs, steps=2)
    assert f.iloc[2] == 400 and f.iloc[4] == 800


def test_blend_weight_decays():
    assert blend_weight(0, 2) == 1 and 0.36 < blend_weight(2, 2) < 0.37


def test_ramp():
    s = pd.Series([0, 0, 0, 0, 200.0])
    assert bool(ramp_events(s, 1000, 0.15, 4).iloc[-1])
