"""Parser tests on a real Energy-Charts file (installed_power for Germany, fetched by the zone_backtest job)."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from data.sources.energy_charts import fetch as ec

SAMPLES = Path(__file__).parent / "samples"


def test_installed_germany_monthly_labels_and_solar_ac():
    js = json.loads((SAMPLES / "installed_de.json").read_text())
    df = ec.parse_installed(js)
    assert df.index[0] == pd.Timestamp("2002-01-01", tz="UTC") and df.index[-1] == pd.Timestamp("2026-12-01", tz="UTC")
    assert df.index.is_monotonic_increasing and len(df) == len(js["time"])
    last = df.iloc[-1]
    # Germany splits solar into AC and DC: generation is AC, so the AC rating is used
    ac = next(p for p in js["production_types"] if p["name"] == "Solar AC")["data"][-1]
    assert last["solar"] == 1000.0 * ac
    assert 60_000 < last["wind_onshore"] < 90_000 and 5_000 < last["wind_offshore"] < 20_000


def test_installed_time_label_forms():
    assert ec._month_start("10.2002") == pd.Timestamp("2002-10-01", tz="UTC")
    assert ec._month_start("2024") == pd.Timestamp("2024-01-01", tz="UTC")
    assert ec._month_start("2025-03-01") == pd.Timestamp("2025-03-01", tz="UTC")


def test_installed_plain_solar_and_nulls():
    js = {"time": ["2024", "2025"], "production_types": [{"name": "Solar", "data": [None, 1.5]},
                                                         {"name": "Wind onshore", "data": [2.0, 2.5]}]}
    df = ec.parse_installed(js)
    assert np.isnan(df["solar"].iloc[0]) and df["solar"].iloc[1] == 1500.0 and "wind_offshore" not in df


def test_tso_forecast_parser():
    s = ec.parse_tso_forecast({"unix_seconds": [1735689600, 1735693200], "forecast_values": [100.0, None]})
    assert s.iloc[0] == 100.0
    assert ec.parse_tso_forecast({}).empty
