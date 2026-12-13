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
    assert "| DE | wind_onshore | 48 | 1.0 |  |  |  | 4.0 | 2.0 | 75.0 | 50.0 |" in text and "| XX | failed: boom" in text


def _synthetic_arc(days, steps, seed):
    rng = np.random.default_rng(seed)
    lat, lon = np.array([54.0, 52.0, 50.0]), np.array([8.0, 10.0])
    n = len(days)
    return {"days": days, "lat": lat, "lon": lon, "steps": np.array(steps),
            "ws100": rng.uniform(2, 15, (n, len(steps), 3, 2)).astype("float16"),
            "ghi_wm2": rng.uniform(0, 500, (n, len(steps), 3, 2)).astype("float16")}


def test_run_zone_end_to_end_on_synthetic_data(tmp_path, monkeypatch):
    import json

    from layers.zones import Zone
    from services.jobs.zone_backtest import run as zb

    days = [str(d.date()) for d in pd.date_range("2026-01-01", "2026-05-31")]
    arcs = {"ifs": _synthetic_arc(days, list(range(21, 49, 3)), 1), "aifs": _synthetic_arc(days, list(range(18, 49, 6)), 2)}
    z = Zone("DE", "Germany", "de", (47.0, 55.5, 5.5, 15.5), "Europe/Berlin")
    # actuals: what the IFS cells imply with known weights, so the fit has something real to find
    feats = zb.zone_features(arcs["ifs"], z.box)
    t, wind = [], []
    for _run, times, w, _s in feats["rows"]:
        t.extend(times)
        wind.extend(w @ np.full(w.shape[1], 0.12))
    s = pd.Series(wind, index=pd.DatetimeIndex(t))
    s = s[~s.index.duplicated()]
    act = pd.DataFrame({"wind_onshore": 60000 * s.clip(0, 1)})
    inst = pd.DataFrame({"wind_onshore": [60000.0] * 5}, index=pd.date_range("2026-01-01", periods=5, freq="MS", tz="UTC"))
    monkeypatch.setattr(zb.energy_charts, "fetch_actuals", lambda *a, **k: act)
    monkeypatch.setattr(zb.energy_charts, "fetch_installed", lambda *a, **k: inst)
    monkeypatch.setattr(zb.energy_charts, "fetch_tso_forecast", lambda *a, **k: act["wind_onshore"] * 1.1)
    r = zb.run_zone(z, arcs, "2026-01-01", "2026-05-31", tmp_path / "raw", tmp_path)
    m = r["metrics"]["wind_onshore"]
    # IFS cells generated the truth (apart from hours two runs share), AIFS is unrelated noise
    assert m["ours_ifs"]["nmae_pct_of_capacity"] < 2.0 < m["ours_aifs"]["nmae_pct_of_capacity"]
    assert m["ours"]["hours"] > 24 * 50 and "skill_vs_tso_pct" in m
    doc = json.loads((tmp_path / "models" / "DE.json").read_text())
    assert set(doc["models"]) == {"ifs", "aifs"} and doc["models"]["ifs"]["techs"]["wind_onshore"]["installed_mw"] == 60000
    f = pd.read_parquet(tmp_path / "backtest" / "DE_wind_onshore.parquet")
    local = pd.DatetimeIndex(f["time"]).tz_convert("Europe/Berlin").normalize()
    assert ((local - pd.DatetimeIndex(f["run"]).tz_convert("Europe/Berlin").normalize()) == pd.Timedelta(days=1)).all()
    assert pd.DatetimeIndex(f["run"]).min() >= pd.Timestamp("2026-04-01", tz="UTC")  # 3 training-only months


def test_one_day_reports_missing_and_failed_runs(tmp_path, monkeypatch):
    from services.jobs.zone_backtest import run as zb

    def missing(day, model="ifs"):
        raise zb.ecmwf_archive.MissingRun("404")

    def gfs_missing(day):
        raise zb.gfs_archive.MissingRun("404")

    def boom(day, model="ifs"):
        raise RuntimeError("503")

    monkeypatch.setattr(zb.ecmwf_archive, "fetch_day", missing)
    monkeypatch.setattr(zb.gfs_archive, "fetch_day", gfs_missing)
    for m in ("ifs", "gfs", "aifs"):
        (tmp_path / m).mkdir()
    assert zb._one_day("2026-01-01", str(tmp_path / "ifs"), "ifs")[1].startswith("missing")
    assert zb._one_day("2026-01-01", str(tmp_path / "gfs"), "gfs")[1].startswith("missing")
    monkeypatch.setattr(zb.ecmwf_archive, "fetch_day", boom)
    assert zb._one_day("2026-01-01", str(tmp_path / "aifs"), "aifs")[1].startswith("failed")
    # a missing run leaves a marker, so the next run does not ask the bucket again (even if it would now fail)
    assert (tmp_path / "ifs" / "2026-01-01.missing").exists()
    assert zb._one_day("2026-01-01", str(tmp_path / "ifs"), "ifs")[1].startswith("missing")
    # a failed fetch leaves no marker: it is tried again next time
    assert not (tmp_path / "aifs" / "2026-01-01.missing").exists()


def test_metrics_skip_tso_with_few_hours():
    import numpy as np
    import pandas as pd

    from services.jobs.zone_backtest import run as zb

    n = 100
    f = pd.DataFrame({"time": pd.date_range("2026-01-01", periods=n, freq="h", tz="UTC"), "installed_mw": 1000.0,
                      "actual_mw": 500.0, "forecast_mw": 510.0, "persistence_mw": 600.0, "tso_mw": np.nan})
    f.loc[:29, "tso_mw"] = 505.0  # TSO on 30 of 100 hours: too few to compare
    m = zb._metrics(f)
    assert "tso" not in m and "skill_vs_tso_pct" not in m and "30 of 100" in m["tso_note"]
    assert m["skill_vs_persistence_pct"] == 90.0
    f["tso_mw"] = 505.0
    assert zb._metrics(f)["skill_vs_tso_pct"] == -100.0


def test_no_later_capacity_before_the_first_figure():
    import pandas as pd

    from services.jobs.zone_backtest import run as zb

    inst = pd.Series([2000.0], index=pd.DatetimeIndex(["2025-06-01"], tz="UTC"))
    t = pd.DatetimeIndex(["2025-03-10", "2025-07-10"], tz="UTC")
    actual = pd.Series([800.0, 900.0, 1500.0], index=pd.DatetimeIndex(["2025-03-01", "2025-03-10", "2025-07-01"], tz="UTC"))
    fb = zb._running_max(actual, t)
    assert list(fb) == [900.0, 1500.0]  # the most seen so far, never a later peak
    assert list(zb._installed_hourly(inst, t, fb, 0)) == [900.0, 2000.0]  # no back-fill from June's figure


def test_walk_forward_drops_runs_whose_targets_reach_the_test_month(monkeypatch):
    import numpy as np
    import pandas as pd

    from services.jobs.zone_backtest import run as zb

    runs = list(pd.date_range("2025-01-01", "2025-05-31", freq="D", tz="UTC"))
    X = np.arange(len(runs), dtype=float)[:, None]
    trained_until = []

    def fit(Xtr, y):
        trained_until.append(runs[int(Xtr[:, 0].max())])
        return np.ones(1)

    monkeypatch.setattr(zb, "fit", fit)
    monkeypatch.setattr(zb, "predict", lambda X, w: X @ w)
    zb._walk_forward(X, np.zeros(len(runs)), runs)
    # first test month is April (three training months); its fit stops at 30 March, not 31 March
    assert trained_until[0] == pd.Timestamp("2025-03-30", tz="UTC")


def _frame(times, val, run="2025-04-01"):
    import pandas as pd

    t = pd.DatetimeIndex(times, tz="UTC")
    return pd.DataFrame({"run": pd.Timestamp(run, tz="UTC"), "time": t, "actual_mw": val, "forecast_mw": val + 1,
                         "persistence_mw": val, "tso_mw": val, "installed_mw": 10 * val})


def test_totals_count_a_later_part_as_zero_before_it_starts():
    from services.jobs.zone_backtest import run as zb

    on = _frame(["2025-04-02 00:00", "2025-04-02 01:00", "2026-04-02 00:00"], 100.0).set_index(["run", "time"])
    off = _frame(["2026-04-02 00:00"], 50.0).set_index(["run", "time"])
    s = zb._sum_parts({"wind_onshore": on, "wind_offshore": off}, ["wind_onshore", "wind_offshore"])
    assert list(s["actual_mw"]) == [100.0, 100.0, 150.0]  # the 2025 hours stay, offshore counted as zero then


def test_hindcast_file_has_forecasts_only(tmp_path):
    import json

    from services.jobs.zone_backtest import run as zb

    (tmp_path / "backtest").mkdir()
    _frame(["2025-04-02 00:00", "2025-04-02 01:00"], 100.0).to_parquet(tmp_path / "backtest" / "DE_solar.parquet")
    zb.write_hindcast(tmp_path, "DE", ["solar", "wind_onshore"], "zone-ws-1.0")
    doc = json.loads((tmp_path / "hindcast" / "DE.json").read_text())
    assert doc["kind"] == "hindcast" and doc["hourly"]["time"] == ["2025-04-02T00:00Z", "2025-04-02T01:00Z"]
    assert doc["hourly"]["solar_mw"] == [101, 101] and "actual_mw" not in json.dumps(doc)
