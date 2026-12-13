import numpy as np
import pandas as pd

from features.zone_wind_solar import cos_zenith, fit, forecast_all, hourly_features, power_curve, predict, sample_cells, select_cells


def synthetic_grid(run="2026-12-13T00:00Z", ws=9.0, ghi=200.0, every=3):
    """A live-format grid (layers/weather_grid npz contents) over part of Germany, steps 0..78 (IFS 3-hourly, AIFS 6)."""
    run = pd.Timestamp(run)
    steps = np.arange(0, 79, every)
    lat = np.arange(55.0, 46.9, -0.25)
    lon = np.arange(5.5, 15.6, 0.25)
    shape = (len(steps), len(lat), len(lon))
    return {"lat": lat.astype("float32"), "lon": lon.astype("float32"),
            "valid_time": np.array([(run + pd.Timedelta(hours=int(s))).timestamp() for s in steps]),
            "interval_h": np.r_[np.nan, np.diff(steps)], "ws100": np.full(shape, ws, "float16"),
            "ghi_wm2": np.full(shape, ghi, "float16"), "t2m_c": np.zeros(shape, "float16"), "run": np.array(run.timestamp())}


def synthetic_model(installed=60000.0, aifs_wind=0.2):
    cells = {"cell_lat": [52.0, 52.5, 53.0], "cell_lon": [10.0, 10.5, 9.0]}
    tech = lambda w: {**cells, "weights": w, "installed_mw": installed, "installed_as_of": "2026-11-01",  # noqa: E731
                      "trained_from": "2025-01-01", "trained_to": "2026-12-01", "n_hours": 100, "backtest": {}}
    return {"DE": {"zone": "DE", "name": "Germany", "tz": "Europe/Berlin", "note": "", "backtest": {},
                   "models": {"ifs": {"techs": {"wind_onshore": tech([0.2, 0.2, 0.2]), "solar": tech([0.3, 0.3, 0.3])}},
                              "aifs": {"techs": {"wind_onshore": tech([aifs_wind] * 3)}}}}}


def test_power_curve_shape():
    cf = power_curve(np.array([0, 2.9, 3, 7.5, 12, 20, 25, 30, np.nan]))
    assert cf[0] == cf[1] == cf[2] == 0 and 0 < cf[3] < 1 and cf[4] == cf[5] == 1 and cf[6] == cf[7] == cf[8] == 0


def test_cos_zenith_noon_vs_night():
    t = pd.DatetimeIndex(["2026-06-21 11:00", "2026-06-21 23:00"], tz="UTC")
    cz = cos_zenith(t, np.array([52.0]), np.array([13.0]))
    assert 0.85 < cz[0, 0] < 0.95 and cz[1, 0] == 0  # Berlin: sun ~61 deg up at midsummer noon


def test_hourly_features_and_fit_recover_weights():
    rng = np.random.default_rng(0)
    steps = np.arange(21, 49, 3)
    lat, lon = np.array([50.0, 52.0]), np.array([8.0, 12.0])
    X_rows, y_rows = [], []
    for d in range(40):
        run = pd.Timestamp("2026-05-01", tz="UTC") + pd.Timedelta(days=d)
        ws = rng.uniform(2, 16, size=(len(steps), 2))
        ghi = rng.uniform(0, 600, size=(len(steps), 2))
        t, w, s = hourly_features(run, steps, ws, ghi, lat, lon)
        assert len(t) == 27 and t[0] == run + pd.Timedelta(hours=21) and w.shape == s.shape == (27, 2)
        X_rows.append(w)
        y_rows.append(w @ np.array([0.7, 0.2]))
    X, y = np.vstack(X_rows), np.concatenate(y_rows)
    wts = fit(X, y)
    assert np.allclose(wts, [0.7, 0.2], atol=1e-6)
    assert np.allclose(predict(X, wts), np.clip(y, 0, 1))


def test_cells_selection_and_sampling():
    lat, lon = np.arange(61, 40.9, -0.5), np.arange(-5, 25.1, 0.5)
    ii, jj = select_cells(lat, lon, (47.0, 55.5, 5.5, 15.5))
    assert len(ii) == 18 * 21 and lat[ii].min() >= 47 and lon[jj].max() <= 15.5
    fine_lat, fine_lon = np.arange(72, 33.9, -0.25), np.arange(-12, 35.1, 0.25)
    i, j = sample_cells(fine_lat, fine_lon, lat[ii], lon[jj])
    assert np.allclose(fine_lat[i], lat[ii]) and np.allclose(fine_lon[j], lon[jj])


def test_live_forecast_from_grid():
    doc = forecast_all({"ifs": synthetic_grid()}, pd.Timestamp("2026-12-13T08:05Z"), synthetic_model())
    de = doc["zones"]["DE"]
    assert doc["contract"] == "zone-forecast/v1" and doc["run"].startswith("2026-12-13T00:00")
    assert de["delivery_day"] == "2026-12-14" and de["delivery_day_hours"] == 24
    h = de["hourly"]
    assert len(h["time"]) == 27 and h["time"][0] == "2026-12-13T21:00:00+00:00"
    wind_cf = float(power_curve(np.array([9.0]))[0])
    assert abs(h["wind_onshore_mw"][5] - round(min(0.6 * wind_cf, 1.0) * 60000)) <= 1
    assert all(v >= 0 for v in h["solar_mw"]) and max(h["solar_mw"]) > 0 and h["solar_mw"][3] == 0  # 00 UTC night
    assert h["wind_solar_total_mw"][5] == h["wind_onshore_mw"][5] + h["solar_mw"][5]


def test_12z_run_is_refused():
    import pytest

    from features.zone_wind_solar import NotA00ZRun

    with pytest.raises(NotA00ZRun):
        forecast_all({"ifs": synthetic_grid("2026-12-13T12:00Z")}, pd.Timestamp("2026-12-13T20:05Z"), synthetic_model())


def test_models_are_blended():
    grids = {"ifs": synthetic_grid(), "aifs": synthetic_grid(every=6)}
    doc = forecast_all(grids, pd.Timestamp("2026-12-13T08:05Z"), synthetic_model(aifs_wind=0.1))
    de = doc["zones"]["DE"]
    cf = float(power_curve(np.array([9.0]))[0])
    assert de["models_used"] == {"solar": ["ifs"], "wind_onshore": ["ifs", "aifs"]}
    assert abs(de["hourly"]["wind_onshore_mw"][5] - round((0.6 * cf + 0.3 * cf) / 2 * 60000)) <= 1


def test_hourly_gfs_grid_is_averaged_to_3h():
    g = synthetic_grid(every=1)
    g["ghi_wm2"][:] = 0
    g["ghi_wm2"][34:37] = np.array([300, 600, 900], "float16")[:, None, None]  # hours ending 34, 35, 36
    model = synthetic_model()["DE"]
    model["models"] = {"gfs": {"techs": {"solar": model["models"]["ifs"]["techs"]["solar"]}}}
    doc = forecast_all({"gfs": g}, pd.Timestamp("2026-12-13T08:05Z"), {"DE": model})
    h = doc["zones"]["DE"]["hourly"]
    noonish = h["time"].index("2026-12-14T11:00:00+00:00")  # in the 3 h interval (33, 36], mean 600 W/m2
    assert h["solar_mw"][noonish] > 0 and doc["zones"]["DE"]["models_used"] == {"solar": ["gfs"]}


def test_a_non_00z_model_is_left_out_not_fatal():
    grids = {"ifs": synthetic_grid(), "gfs": synthetic_grid("2026-12-13T06:00Z", every=1)}
    model = synthetic_model()
    doc = forecast_all(grids, pd.Timestamp("2026-12-13T10:05Z"), model)
    assert doc["models"] == ["ifs"] and doc["models_left_out"] == {"gfs": "2026-12-13 06Z run"}
    assert "DE" in doc["zones"]


def test_committed_models_forecast_every_zone():
    """The trained models in models/ load and give a sane forecast for each zone from a Europe-wide grid."""
    from features.zone_wind_solar import load_models

    models = load_models()
    assert "DE" in models and len(models) >= 10
    def europe(run, every):
        g = synthetic_grid(run, ws=9.0, ghi=300.0, every=every)
        lat, lon = np.arange(62.0, 40.9, -0.25), np.arange(-6.0, 26.1, 0.25)
        n = len(g["valid_time"])
        shape = (n, len(lat), len(lon))
        return g | {"lat": lat.astype("float32"), "lon": lon.astype("float32"), "ws100": np.full(shape, 9.0, "float16"),
                    "ghi_wm2": np.full(shape, 300.0, "float16"), "t2m_c": np.zeros(shape, "float16")}
    grids = {"ifs": europe("2026-12-13T00:00Z", 3), "aifs": europe("2026-12-13T00:00Z", 6), "gfs": europe("2026-12-13T00:00Z", 1)}
    doc = forecast_all(grids, pd.Timestamp("2026-12-13T08:05Z"), models)
    assert not doc.get("zones_failed"), doc.get("zones_failed")
    assert doc["partial_blend"] is False and doc["models_trained"] == ["aifs", "gfs", "ifs"]
    early = forecast_all({"gfs": grids["gfs"]}, pd.Timestamp("2026-12-13T05:05Z"), models)
    assert early["partial_blend"] is True and early["models"] == ["gfs"]
    assert set(doc["zones"]) == set(models)
    for code, z in doc["zones"].items():
        for key, vals in z["hourly"].items():
            if key.endswith("_mw") and key[:-3] in z["installed_mw"]:
                cap = z["installed_mw"][key[:-3]]["mw"] if isinstance(z["installed_mw"][key[:-3]], dict) else z["installed_mw"][key[:-3]]
                assert all(0 <= v <= 1.3 * cap for v in vals), (code, key)
