from datetime import UTC, datetime, timedelta

from services.jobs.health_check import check
from services.jobs.health_check.check import evaluate

NOW = datetime(2026, 12, 10, 12, tzinfo=UTC)
GOOD = {"issue_time": (NOW - timedelta(hours=3)).isoformat(), "models": {"ifs": {}}, "states": {"IN-RJ": {}, "IN-GJ": {}, "IN-TN": {}}}


def test_fresh_document_is_healthy():
    assert evaluate(GOOD, NOW) == []


def test_stale_and_missing_state_are_reported():
    doc = dict(GOOD, issue_time=(NOW - timedelta(hours=20)).isoformat(), states={"IN-RJ": {}})
    p = evaluate(doc, NOW)
    assert any("old" in x for x in p) and any("IN-GJ" in x for x in p)


class _R:
    def __init__(self, code, body=None):
        self.status_code, self._b = code, body

    def json(self):
        return self._b


def test_check_reports_api_down():
    def get(url, timeout):
        return _R(200, GOOD) if url.endswith("latest.json") else _R(503)
    assert check("https://x", NOW, get) == ["/v1/weather/point HTTP 503"]
