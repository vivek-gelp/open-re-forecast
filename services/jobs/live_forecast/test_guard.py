import pandas as pd

from services.jobs.live_forecast.guard import decide, expected_run


class _R:
    def __init__(self, code):
        self.status_code = code


def T(s):
    return pd.Timestamp(s, tz="UTC")


def test_expected_run_follows_publication_times():
    assert expected_run(T("2026-12-13 07:00")) == T("2026-12-12 12:00")
    assert expected_run(T("2026-12-13 07:40")) == T("2026-12-13 00:00")
    assert expected_run(T("2026-12-13 20:00")) == T("2026-12-13 12:00")


def test_decide_skips_done_or_unpublished_runs():
    ok = lambda url, timeout: _R(200)  # noqa: E731
    missing = lambda url, timeout: _R(404)  # noqa: E731
    latest = {"models": {"ifs": {"run": "2026-12-13T00:00:00+00:00"}}}
    assert decide(latest, T("2026-12-13 08:15"), ok)[0] is False          # already made from today's 00Z
    old = {"models": {"ifs": {"run": "2026-12-12T12:00:00+00:00"}}}
    assert decide(old, T("2026-12-13 08:15"), ok)[0] is True
    assert decide(old, T("2026-12-13 08:15"), missing)[0] is False        # 00Z not on the bucket yet
    assert decide(None, T("2026-12-13 08:15"), ok)[0] is True
