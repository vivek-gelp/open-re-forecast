from datetime import UTC, datetime, timedelta

from services.jobs.health_check import check
from services.jobs.health_check.check import evaluate, evaluate_zones

NOW = datetime(2026, 12, 10, 12, tzinfo=UTC)
GOOD = {"issue_time": (NOW - timedelta(hours=3)).isoformat(), "models": {"ifs": {}}, "states": {"IN-RJ": {}, "IN-GJ": {}, "IN-TN": {}}}


def test_fresh_document_is_healthy():
    assert evaluate(GOOD, NOW) == []


def test_stale_and_missing_state_are_reported():
    doc = dict(GOOD, issue_time=(NOW - timedelta(hours=20)).isoformat(), states={"IN-RJ": {}})
    p = evaluate(doc, NOW)
    assert any("old" in x for x in p) and any("IN-GJ" in x for x in p)


def test_yesterdays_zone_run_is_fine_before_the_late_morning_job():
    # 13:50 UTC, today's live job not yet run: the newest zone forecast is yesterday's 00Z run
    at = datetime(2026, 12, 23, 13, 50, tzinfo=UTC)
    assert evaluate_zones({"run": "2026-12-22T00:00:00+00:00", "zones": {"DE": {}}}, at) == []


class _R:
    def __init__(self, code, body=None):
        self.status_code, self._b = code, body

    def json(self):
        return self._b


SCORES = {"generated_at": (NOW - timedelta(hours=5)).isoformat()}
ZONES = {"run": (NOW - timedelta(hours=12)).isoformat(), "zones": {"DE": {}}}


def _post_ok(url, json, headers, timeout):
    return _R(200, {"jsonrpc": "2.0", "id": 1, "result": {}})


def test_check_reports_api_down():
    def get(url, timeout):
        if url.endswith("latest.json"):
            return _R(200, GOOD)
        if url.endswith("/v1/scores"):
            return _R(200, SCORES)
        if "zone-forecast" in url:
            return _R(200, ZONES)
        return _R(503) if "13.4" in url else _R(200, {})
    assert check("https://x", NOW, get, _post_ok) == ["/v1/weather/point (lat=52.5&lon=13.4) HTTP 503"]


def test_check_reports_stale_scores_and_mcp_down():
    def get(url, timeout):
        if url.endswith("latest.json"):
            return _R(200, GOOD)
        if url.endswith("/v1/scores"):
            return _R(200, {"generated_at": (NOW - timedelta(hours=31)).isoformat()})
        if "zone-forecast" in url:
            return _R(200, {"run": (NOW - timedelta(hours=50)).isoformat(), "zones": {}})
        return _R(200, {})

    def post(url, json, headers, timeout):
        return _R(404, {})
    p = check("https://x", NOW, get, post)
    assert any("scores are 31.0 h old" in x for x in p) and "/mcp initialize HTTP 404" in p
    assert any("run 50.0 h old" in x for x in p) and "zone DE missing from the zone forecast" in p
