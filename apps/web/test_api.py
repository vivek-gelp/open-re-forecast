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


def _write_grid(dirpath, region="in", lat=(27.5, 27.75), lon=(71.75, 72.0)):
    dirpath = dirpath / region
    dirpath.mkdir(parents=True, exist_ok=True)
    t = pd.date_range(pd.Timestamp.now(tz="UTC").normalize(), periods=25, freq="3h")
    shape = (len(t), 2, 2)
    ghi = np.full(shape, 400.0)
    ghi[0] = np.nan
    np.savez_compressed(dirpath / "ifs.npz", lat=np.array(lat, "float32"), lon=np.array(lon, "float32"),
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
    assert rw == {"/v1/plant-forecast": "/api/plant-forecast", "/v1/weather/point": "/api/weather", "/v1/weather/grid": "/api/weather-grid",
                  "/v1/forecast": "/api/forecast", "/v1/zone-forecast/history": "/api/zone-history",
                  "/v1/zone-forecast": "/api/zone-forecast", "/v1/scores": "/api/scores",
                  "/mcp": "/api/mcp"}
    for dest in rw.values():
        assert (API / f"{dest.split('/')[-1]}.py").exists()


def test_functions_import_like_vercel(tmp_path):
    """Vercel loads api/<name>.py by file path with only the task root on sys.path, not api/ itself."""
    import subprocess

    for name in ("weather", "weather-grid", "plant-forecast", "forecast", "zone-forecast", "zone-history", "scores", "mcp",
                 "cron-dispatch"):
        code = (
            "import importlib.util, sys\n"
            f"spec = importlib.util.spec_from_file_location('m', {str(API / (name + '.py'))!r})\n"
            "spec.loader.exec_module(importlib.util.module_from_spec(spec))\n"
        )
        r = subprocess.run([sys.executable, "-I", "-c", code], cwd=tmp_path, capture_output=True, text=True)
        assert r.returncode == 0, f"{name}: {r.stderr[-400:]}"


def _site_data(tmp_path, monkeypatch):
    """A site data folder like the live job publishes: grids per region, forecast and public scores."""
    import json

    common = _load("_common")
    monkeypatch.setattr(common, "GRID_DIR", tmp_path / "grids")
    monkeypatch.setattr(common, "DATA_DIR", tmp_path)
    sys.modules["_common"] = common
    _write_grid(tmp_path / "grids")
    _write_grid(tmp_path / "grids", "eu", lat=(52.5, 52.75), lon=(13.25, 13.5))
    fc = json.loads(FORECAST_SAMPLE.read_text())
    day = fc["states"]["IN-RJ"]["days"][0]["date"]  # the sample has its blocks removed; add two in the live format
    fc["states"]["IN-RJ"]["blocks"] = [{"start": f"{day}T00:00:00+05:30", "solar_p50_mw": 0.0},
                                       {"start": "2099-01-01T00:00:00+05:30", "solar_p50_mw": 0.0}]
    (tmp_path / "forecast").mkdir()
    (tmp_path / "forecast" / "latest.json").write_text(json.dumps(fc))
    (tmp_path / "scores").mkdir()
    (tmp_path / "scores" / "latest.json").write_text(json.dumps({
        "contract": "scores/v1", "published": True, "basis": "geographic", "truth": {"last_day": "2026-12-11"},
        "scores": {"summary": [{"state_code": "IN-RJ", "horizon": "day_ahead", "tech": "re", "nmae": 0.1, "n_days": 1},
                               {"state_code": "IN-TN", "horizon": "day_ahead", "tech": "re", "nmae": 0.2, "n_days": 1}]}}))
    return fc


FORECAST_SAMPLE = Path(__file__).parents[2] / "features" / "accuracy" / "samples" / "forecast_20261210T1637Z.json"


def test_regions_match_the_sources():
    from data.sources import REGIONS

    assert _load("_common").REGIONS == REGIONS


def test_weather_point_in_europe_and_outside_coverage(tmp_path, monkeypatch):
    _site_data(tmp_path, monkeypatch)
    w = _load("weather")
    st, body = w.handle({"lat": "52.52", "lon": "13.4"})
    assert st == 200 and body["region"] == "eu" and "ifs" in body["models"]
    st, body = w.handle({"lat": "40.7", "lon": "-74.0"})
    assert st == 400 and "Europe" in body["error"] and "India" in body["error"]
    wg = _load("weather-grid")
    t = (pd.Timestamp.now(tz="UTC").normalize() + pd.Timedelta(hours=6)).isoformat()
    st, body = wg.handle({"valid_time": t, "bbox": "13,52,14,53"})
    assert st == 200 and body["region"] == "eu"


def test_state_forecast_api(tmp_path, monkeypatch):
    fc = _site_data(tmp_path, monkeypatch)
    f = _load("forecast")
    st, body = f.handle({})
    assert st == 200 and body["contract"] == fc["contract"] and set(body["states"]) == set(fc["states"])
    assert all("blocks" not in s for s in body["states"].values())
    day = fc["states"]["IN-RJ"]["days"][0]["date"]
    st, body = f.handle({"state": "in-rj", "date": day, "blocks": "1"})
    rj = body["states"]["IN-RJ"]
    assert st == 200 and list(body["states"]) == ["IN-RJ"] and [d["date"] for d in rj["days"]] == [day]
    assert [b["start"] for b in rj["blocks"]] == [f"{day}T00:00:00+05:30"]
    assert f.handle({"state": "IN-XX"})[0] == 404
    assert f.handle({"state": "IN-RJ", "date": "1999-01-01"})[0] == 404


def test_scores_api(tmp_path, monkeypatch):
    _site_data(tmp_path, monkeypatch)
    s = _load("scores")
    st, body = s.handle({"state": "IN-TN"})
    assert st == 200 and [r["state_code"] for r in body["scores"]["summary"]] == ["IN-TN"]


def test_mcp_initialize_list_and_call(tmp_path, monkeypatch):
    import json

    _site_data(tmp_path, monkeypatch)
    m = _load("mcp")

    def call(msg):
        return m.handle_body(json.dumps(msg).encode())

    def tool(i, name, args):
        return call({"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": name, "arguments": args}})

    st, r = call({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                  "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}})
    assert st == 200 and r["result"]["protocolVersion"] == "2025-06-18" and "tools" in r["result"]["capabilities"]
    assert call({"jsonrpc": "2.0", "method": "notifications/initialized"}) == (202, None)
    st, r = call({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    names = [t["name"] for t in r["result"]["tools"]]
    assert names == ["get_state_forecast", "get_zone_forecast", "get_accuracy", "get_weather_point", "get_weather_grid"]
    assert all("rest" not in t and t["inputSchema"]["type"] == "object" for t in r["result"]["tools"])
    st, r = tool(3, "get_state_forecast", {"state": "IN-GJ"})
    res = r["result"]
    assert res["isError"] is False and list(res["structuredContent"]["states"]) == ["IN-GJ"]
    assert json.loads(res["content"][0]["text"]) == res["structuredContent"]
    st, r = tool(4, "get_weather_point", {"lat": 52.52, "lon": 13.4})
    assert r["result"]["structuredContent"]["region"] == "eu"
    st, r = tool(5, "get_weather_point", {"lat": 0, "lon": 0})
    assert r["result"]["isError"] is True
    st, r = call({"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "nope"}})
    assert r["error"]["code"] == -32602
    st, r = call({"jsonrpc": "2.0", "id": 7, "method": "resources/list"})
    assert r["error"]["code"] == -32601
    assert m.handle_body(b"{bad")[0] == 400
    st, r = m.handle_body(json.dumps([{"jsonrpc": "2.0", "id": 8, "method": "ping"},
                                      {"jsonrpc": "2.0", "method": "notifications/initialized"}]).encode())
    assert st == 200 and r == [{"jsonrpc": "2.0", "id": 8, "result": {}}]


def test_weather_point_bad_dates_give_400(tmp_path, monkeypatch):
    _site_data(tmp_path, monkeypatch)
    w = _load("weather")
    for q in ({"start": "zzz"}, {"end": "2026-13-45"}):
        st, body = w.handle({"lat": "52.52", "lon": "13.4", **q})
        assert st == 400 and "start and end" in body["error"]


def test_mcp_rejects_bad_params_hides_errors_and_caps_size(tmp_path, monkeypatch):
    import json

    _site_data(tmp_path, monkeypatch)
    m = _load("mcp")

    def call(msg):
        return m.handle_body(json.dumps(msg).encode())

    st, r = call({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": [1, 2]})
    assert st == 200 and r["error"]["code"] == -32602
    st, r = call({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                  "params": {"name": "get_accuracy", "arguments": ["x"]}})
    assert r["error"]["code"] == -32602

    def boom(_q):
        raise RuntimeError("secret internal detail /var/task/x.py")

    monkeypatch.setattr(m, "_rest", lambda name: boom)
    st, r = call({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "get_accuracy"}})
    text = r["result"]["content"][0]["text"]
    assert r["result"]["isError"] is True and "secret" not in text and "/var/task" not in text

    assert m.handle_body(b" " * (m.MAX_BODY + 1))[0] == 413
    batch = [{"jsonrpc": "2.0", "id": i, "method": "ping"} for i in range(m.MAX_BATCH + 1)]
    assert call(batch)[0] == 400
    assert call(batch[: m.MAX_BATCH])[0] == 200


def _zones_file(tmp_path):
    """A zones file from synthetic weather and a synthetic model (made by features/zone_wind_solar's test helpers)."""
    (tmp_path / "forecast" / "zones.json").write_text((Path(__file__).parent / "samples" / "zones_synthetic.json").read_text())


def test_zone_forecast_api_and_mcp(tmp_path, monkeypatch):
    import json

    _site_data(tmp_path, monkeypatch)
    z = _load("zone-forecast")
    assert z.handle({})[0] == 503
    _zones_file(tmp_path)
    st, body = z.handle({"zone": "DE-LU"})
    de = body["zones"]["DE"]
    assert st == 200 and body["contract"] == "zone-forecast/v1" and de["delivery_day"] == "2026-12-14"
    assert len(de["hourly"]["time"]) == 24 and "in_delivery_day" not in de
    st, body = z.handle({"zone": "DE", "all_hours": "1"})
    assert len(body["zones"]["DE"]["hourly"]["time"]) == 27
    assert z.handle({"zone": "XX"})[0] == 404
    assert z.handle({"zone": "all"})[0] == 200
    f = _load("forecast")
    st, body = f.handle({"zone": "DE"})
    assert st == 200 and "DE" in body["zones"]
    m = _load("mcp")
    st, r = m.handle_body(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                      "params": {"name": "get_zone_forecast", "arguments": {"zone": "DE"}}}).encode())
    assert r["result"]["isError"] is False and r["result"]["structuredContent"]["zones"]["DE"]["delivery_day_hours"] == 24


def test_zone_forecast_past_runs(tmp_path, monkeypatch):
    _site_data(tmp_path, monkeypatch)
    z = _load("zone-forecast")
    _zones_file(tmp_path)
    hist = tmp_path / "forecast" / "zones" / "history"
    hist.mkdir(parents=True)
    (hist / "20261213T00Z.json").write_text((tmp_path / "forecast" / "zones.json").read_text())
    assert z.handle({"runs": "1"}) == (200, {"contract": "zone-forecast/v1", "runs": ["2026-12-13"]})
    st, body = z.handle({"run": "2026-12-13", "zone": "DE"})
    assert st == 200 and body["zones"]["DE"]["delivery_day"] == "2026-12-14"
    st, body = z.handle({"run": "2026-12-01"})
    assert st == 404 and body["first_run"] == "2026-12-13"
    assert z.handle({"run": "13-12-2026"})[0] == 400
    assert z.handle({"run": "../../x"})[0] == 400


def test_cron_dispatch_needs_secret_and_token():
    c = _load("cron-dispatch")
    assert c.handle("Bearer x", env={})[0] == 503
    env = {"CRON_SECRET": "s3cret", "GH_DISPATCH_TOKEN": "tok"}
    assert c.handle("Bearer wrong", env=env)[0] == 401
    sent = {}

    class _Resp:
        status = 204

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def opener(req, timeout):
        sent["url"], sent["auth"], sent["body"] = req.full_url, req.headers["Authorization"], req.data
        return _Resp()

    st, body = c.handle("Bearer s3cret", env=env, opener=opener)
    assert st == 200 and sent["url"].endswith("/actions/workflows/live.yml/dispatches")
    assert sent["auth"] == "Bearer tok" and b'"force": "false"' in sent["body"]

    def boom(req, timeout):
        raise OSError("tok leaked?")

    st, body = c.handle("Bearer s3cret", env=env, opener=boom)
    assert st == 502 and "tok" not in json_dumps(body)


def json_dumps(x):
    import json

    return json.dumps(x)


def test_zone_scores_api(tmp_path, monkeypatch):
    import json

    _site_data(tmp_path, monkeypatch)
    s = _load("scores")
    assert s.handle({"zone": "DE"})[0] == 503
    (tmp_path / "scores" / "zones.json").write_text(json.dumps({"contract": "zone-scores/v1", "summary": [
        {"zone": "DE", "series": "wind_onshore", "window_days": 7}, {"zone": "FR", "series": "solar", "window_days": 7}]}))
    st, body = s.handle({"zone": "DE-LU"})
    assert st == 200 and [r["zone"] for r in body["summary"]] == ["DE"]
    assert len(s.handle({"zone": "all"})[1]["summary"]) == 2


def test_errors_are_not_cached():
    import io

    common = _load("_common")

    class H:
        def __init__(self):
            self.headers, self.wfile = {}, io.BytesIO()

        def send_response(self, status):
            self.status = status

        def send_header(self, k, v):
            self.headers[k] = v

        def end_headers(self):
            pass

    ok, err = H(), H()
    common.send(ok, 200, {}, cache=300)
    common.send(err, 503, {"error": "x"}, cache=300)
    assert ok.headers["Cache-Control"] == "public, max-age=300" and err.headers["Cache-Control"] == "no-store"


def test_zone_history_merges_hindcast_and_issued(tmp_path, monkeypatch):
    import json

    _site_data(tmp_path, monkeypatch)
    h = _load("zone-history")
    assert h.handle({"zone": "DE"})[0] == 404
    assert h.handle({})[0] == 400 and h.handle({"zone": "../x"})[0] == 400
    _zones_file(tmp_path)
    issued = json.loads((tmp_path / "forecast" / "zones.json").read_text())
    hist = tmp_path / "forecast" / "zones" / "history"
    hist.mkdir(parents=True)
    (hist / "20261213T00Z.json").write_text(json.dumps(issued))
    de = issued["zones"]["DE"]
    first_issued = [t for t, k in zip(de["hourly"]["time"], de["in_delivery_day"], strict=True) if k][0]
    hc = tmp_path / "forecast" / "zones" / "hindcast"
    hc.mkdir()
    t0 = "2026-12-13T05:00Z"
    t1 = __import__("pandas").Timestamp(first_issued).strftime("%Y-%m-%dT%H:%MZ")
    (hc / "DE.json").write_text(json.dumps({"zone": "DE", "kind": "hindcast", "model_version": "zone-ws-1.0", "method": "m",
                                            "from": t0, "to": t1, "hourly": {"time": [t0, t1], "solar_mw": [1, 2]}}))
    st, body = h.handle({"zone": "DE-LU", "from": "2026-12-13", "to": "2026-12-14"})
    assert st == 200 and body["hourly"]["time"][0] == t0 and body["hourly"]["kind"][0] == "hindcast"
    i = body["hourly"]["time"].index(t1)
    assert body["hourly"]["kind"][i] == "issued"  # issued replaces the hindcast for the same hour
    assert body["hourly"]["kind"].count("issued") == 24
    assert h.handle({"zone": "DE", "from": "2024-01-01", "to": "2026-01-01"})[0] == 400
    assert h.handle({"zone": "DE", "from": "13-12-2026"})[0] == 400
