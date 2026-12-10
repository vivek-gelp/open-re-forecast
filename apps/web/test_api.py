import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

API = Path(__file__).parent / "api"
sys.path.insert(0, str(API))


def _load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), API / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _write_grid(dirpath):
    t = pd.date_range(pd.Timestamp.now(tz="UTC").normalize(), periods=25, freq="3h")
    shape = (len(t), 2, 2)
    ghi = np.full(shape, 400.0)
    ghi[0] = np.nan
    np.savez_compressed(dirpath / "ifs.npz", lat=np.array([27.5, 27.75], "float32"), lon=np.array([71.75, 72.0], "float32"),
                        valid_time=np.array([x.timestamp() for x in t]), interval_h=np.array([np.nan] + [3.0] * 24),
                        ghi_wm2=ghi.astype("float16"), ws100=np.full(shape, 6, "float16"), t2m_c=np.full(shape, 25, "float16"),
                        run=np.array(t[0].timestamp()))


def test_plant_forecast_auth_and_validation(tmp_path, monkeypatch):
    common = _load("_common")
    monkeypatch.setattr(common, "GRID_DIR", tmp_path)
    sys.modules["_common"] = common
    _write_grid(tmp_path)
    pf = _load("plant-forecast")
    monkeypatch.setenv("PLANT_API_TOKENS", "abc")
    assert pf.handle({}, {})[0] == 401
    h = {"Authorization": "Bearer abc"}
    assert pf.handle({"lat": "50", "lon": "10", "capacity_ac_kw": "1", "start": "2026-01-01"}, h)[0] == 400
    day = (pd.Timestamp.now(tz="Asia/Kolkata") + pd.Timedelta(days=1)).date().isoformat()
    st, body = pf.handle({"lat": "27.6", "lon": "71.9", "capacity_ac_kw": "50000", "capacity_dc_kwp": "65000", "start": day}, h)
    assert st == 200 and len(body["blocks"]) == 96


def test_weather_point(tmp_path, monkeypatch):
    common = _load("_common")
    monkeypatch.setattr(common, "GRID_DIR", tmp_path)
    sys.modules["_common"] = common
    _write_grid(tmp_path)
    w = _load("weather")
    st, body = w.handle({"lat": "27.6", "lon": "71.9"})
    assert st == 200 and body["contract"] == "weather/v1" and "ifs" in body["models"]


def test_weather_grid_and_point_window(tmp_path, monkeypatch):
    common = _load("_common")
    monkeypatch.setattr(common, "GRID_DIR", tmp_path)
    sys.modules["_common"] = common
    _write_grid(tmp_path)
    wg = _load("weather-grid")
    t = (pd.Timestamp.now(tz="UTC").normalize() + pd.Timedelta(hours=6)).isoformat()
    st, body = wg.handle({"valid_time": t, "bbox": "71,27,73,28", "vars": "ghi,ws100"})
    assert st == 200 and body["contract"] == "weather/v1" and len(body["fields"]["ghi"]) == len(body["lat"]) == 2
    assert wg.handle({"valid_time": t, "bbox": "0,0,1,1"})[0] == 400
    assert wg.handle({"valid_time": "2020-01-01T00:00Z", "bbox": "71,27,73,28"})[0] == 422
    w = _load("weather")
    day = pd.Timestamp.now(tz="Asia/Kolkata").date().isoformat()
    st, body = w.handle({"lat": "27.6", "lon": "71.9", "start": day, "end": day})
    assert st == 200 and 0 < len(body["models"]["ifs"]["valid_time"]) < 25


def test_routes_match_contracts():
    import json
    rw = {r["source"]: r["destination"] for r in json.loads((Path(__file__).parents[2] / "vercel.json").read_text())["rewrites"]}
    assert rw == {"/v1/plant-forecast": "/api/plant-forecast", "/v1/weather/point": "/api/weather", "/v1/weather/grid": "/api/weather-grid"}
    for dest in rw.values():
        assert (API / f"{dest.split('/')[-1]}.py").exists()


def test_functions_import_like_vercel(tmp_path):
    """Vercel loads api/<name>.py by file path with only the task root on sys.path, not api/ itself."""
    import subprocess

    for name in ("weather", "weather-grid", "plant-forecast"):
        code = (
            "import importlib.util, sys\n"
            f"spec = importlib.util.spec_from_file_location('m', {str(API / (name + '.py'))!r})\n"
            "spec.loader.exec_module(importlib.util.module_from_spec(spec))\n"
        )
        r = subprocess.run([sys.executable, "-I", "-c", code], cwd=tmp_path, capture_output=True, text=True)
        assert r.returncode == 0, f"{name}: {r.stderr[-400:]}"
