import json
import shutil
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from data.sources import cea_re
from services.jobs.truth_ingest import run as job

SAMPLES = Path(cea_re.__file__).parent / "samples"
FC = Path(__file__).parents[3] / "features" / "accuracy" / "samples" / "forecast_20261210T1637Z.json"


def _fake_fetch(d, raw):
    src = SAMPLES / f"Report-{d.isoformat()}.xlsx"
    if not src.exists():
        return None
    out = Path(raw) / "cea_re" / src.name
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(src, out)
    return out, {"url": f"https://example/{src.name}", "fetched_at": "2026-12-10T00:00:00+00:00"}


def test_ingest_scores_and_stays_unpublished(tmp_path, monkeypatch):
    monkeypatch.setattr(job.cea_re, "fetch_day", _fake_fetch)
    (tmp_path / "forecast" / "history").mkdir(parents=True)
    f = json.loads(FC.read_text())
    f["issue_time"] = "2026-12-07T16:37:09+00:00"  # issued 7 Dec 22:07 IST: D+2 for 9 Dec
    f["states"]["IN-RJ"]["days"][0]["date"] = "2026-12-09"
    (tmp_path / "forecast" / "history" / "a.json").write_text(json.dumps(f))
    (tmp_path / "forecast" / "history" / "bad.json").write_text(json.dumps(f))
    (tmp_path / "forecast" / "EXCLUDE_FROM_SCORING.md").write_text("| forecast/history/bad.json | m8 | x |\n")
    out = job.run(tmp_path, days=3, today=date(2026, 12, 10), basis=None)
    clean = pd.read_csv(tmp_path / "truth" / "clean" / "cea_re.csv")
    assert set(clean["date"]) == {"2026-12-08", "2026-12-09"} and clean["country_code"].eq("IND").all()
    assert out["published"] is False and out["scores"] is None and out["forecasts_scored"] == 1
    assert out["truth"]["missing_recent_days"] == ["2026-12-07"]
    geo = out["unpublished_by_basis"]["geographic"]["days"]
    rj = [d for d in geo if d["state_code"] == "IN-RJ" and d["date"] == "2026-12-09"]
    assert rj and rj[0]["solar_actual"] == 159.4 and rj[0]["horizon"] == "d_plus_2"
    # re-running is safe: same rows, no duplicates
    job.run(tmp_path, days=3, today=date(2026, 12, 10), basis="geographic")
    assert len(pd.read_csv(tmp_path / "truth" / "clean" / "cea_re.csv")) == len(clean)


def test_merged_territory_rows_add_up(tmp_path, monkeypatch):
    monkeypatch.setattr(job.cea_re, "fetch_day", _fake_fetch)
    job.ingest(tmp_path, days=1, today=date(2026, 5, 25))  # returns truth, missing, unverified
    clean = pd.read_csv(tmp_path / "truth" / "clean" / "cea_re.csv")
    assert (clean[["state_code", "date", "basis"]].value_counts() == 1).all()


def test_report_without_totals_is_skipped_not_scored(tmp_path, monkeypatch):
    monkeypatch.setattr(job.cea_re, "fetch_day", _fake_fetch)
    truth, missing, unverified = job.ingest(tmp_path, days=1, today=date(2025, 10, 15))
    assert truth.empty and missing == []
    assert unverified[0]["date"] == "2025-10-14" and "no totals" in unverified[0]["reason"]


def test_refetched_day_replaces_stored_rows_not_added(tmp_path, monkeypatch):
    monkeypatch.setattr(job.cea_re, "fetch_day", _fake_fetch)
    job.ingest(tmp_path, days=1, today=date(2026, 12, 10))
    p = tmp_path / "truth" / "clean" / "cea_re.csv"
    first = pd.read_csv(p)
    edited = first.copy()  # a stored row that differs from the fresh parse (revised report, hand fix)
    edited.loc[edited["state_code"] == "IN-RJ", ["solar_mu", "total_re_mu"]] += 1.0
    edited.to_csv(p, index=False)
    job.ingest(tmp_path, days=1, today=date(2026, 12, 10))
    again = pd.read_csv(p)
    assert len(again) == len(first)
    key = ["state_code", "date", "basis"]
    pd.testing.assert_frame_equal(again.sort_values(key).reset_index(drop=True)[["solar_mu", "total_re_mu"]],
                                  first.sort_values(key).reset_index(drop=True)[["solar_mu", "total_re_mu"]])


def test_two_row_territory_is_summed_once_across_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(job.cea_re, "fetch_day", _fake_fetch)
    job.ingest(tmp_path, days=1, today=date(2026, 5, 25))
    once = pd.read_csv(tmp_path / "truth" / "clean" / "cea_re.csv")
    p = tmp_path / "truth" / "clean" / "cea_re.csv"
    e = once.copy()
    e.loc[e["state_code"] == "IN-DH", "total_re_mu"] += 0.5  # stored version differs
    e.to_csv(p, index=False)
    job.ingest(tmp_path, days=1, today=date(2026, 5, 25))
    twice = pd.read_csv(p)
    dh = lambda t: t[t["state_code"] == "IN-DH"].sort_values("basis")["total_re_mu"].tolist()  # noqa: E731
    assert dh(twice) == dh(once)


def test_public_file_hides_numbers_until_published(tmp_path, monkeypatch):
    monkeypatch.setattr(job.cea_re, "fetch_day", _fake_fetch)
    (tmp_path / "forecast" / "history").mkdir(parents=True)
    f = json.loads(FC.read_text())
    f["issue_time"] = "2026-12-07T16:37:09+00:00"
    f["states"]["IN-RJ"]["days"][0]["date"] = "2026-12-09"
    (tmp_path / "forecast" / "history" / "a.json").write_text(json.dumps(f))
    job.run(tmp_path, days=3, today=date(2026, 12, 10), basis=None)
    pub = json.loads((tmp_path / "scores" / "public.json").read_text())
    assert pub["published"] is False and pub["matched_forecast_days"] >= 1
    assert pub["live_since"] == "2026-12-07"  # issued 7 Dec 22:07 IST
    def keys(o):
        return set(o) | set().union(*(keys(v) for v in o.values() if isinstance(v, dict))) if isinstance(o, dict) else set()
    assert not keys(pub) & {"days", "summary", "scores", "unpublished_by_basis", "solar_actual", "nmae"}
    job.run(tmp_path, days=3, today=date(2026, 12, 10), basis="geographic")
    pub = json.loads((tmp_path / "scores" / "public.json").read_text())
    assert pub["published"] is True and pub["scores"]["summary"] and "unpublished_by_basis" not in pub
    # CEA terms: derived numbers only, so no printed actuals or persistence values in the public file
    assert not keys(pub) & {"days", "solar_actual", "wind_actual", "solar_persist", "wind_persist"}
    assert "solar_actual" not in json.dumps(pub)


def _tamper(src, dest):
    import openpyxl
    if Path(src) != Path(dest):
        shutil.copy(src, dest)
    wb = openpyxl.load_workbook(dest)
    for row in wb["Generation"].iter_rows():
        if "Rajasthan" in str(row[0].value):
            row[2].value = 200.0
    wb.save(dest)


def test_day_failing_its_own_totals_is_skipped_and_listed(tmp_path, monkeypatch):
    def fetch(d, raw):
        got = _fake_fetch(d, raw)
        if got and d == date(2026, 12, 9):
            _tamper(got[0], got[0])
        return got
    monkeypatch.setattr(job.cea_re, "fetch_day", fetch)
    truth, missing, unverified = job.ingest(tmp_path, days=2, today=date(2026, 12, 10))
    assert set(truth["date"]) == {"2026-12-08"}
    assert unverified == [{"date": "2026-12-09", "reason": unverified[0]["reason"]}] and "Rajasthan" in unverified[0]["reason"]


def test_every_day_failing_totals_stops_the_run(tmp_path, monkeypatch):
    def fetch(d, raw):
        got = _fake_fetch(d, raw)
        if got:
            _tamper(got[0], got[0])
        return got
    monkeypatch.setattr(job.cea_re, "fetch_day", fetch)
    with pytest.raises(cea_re.TotalsError):
        job.ingest(tmp_path, days=3, today=date(2026, 12, 10))


def _fetch_with_bad_days(bad_days):
    def fetch(d, raw):
        if d in bad_days:  # a report whose totals don't add up
            out = Path(raw) / "cea_re" / f"Report-{d.isoformat()}.xlsx"
            out.parent.mkdir(parents=True, exist_ok=True)
            _tamper(SAMPLES / "Report-2026-12-09.xlsx", out)
            return out, {"url": "https://example/bad", "fetched_at": "2026-12-10T00:00:00+00:00"}
        return _fake_fetch(d, raw)
    return fetch


def test_three_bad_totals_days_in_window_stop_the_run(tmp_path, monkeypatch):
    bad = {date(2026, 12, 7), date(2026, 12, 6), date(2026, 12, 5)}
    monkeypatch.setattr(job.cea_re, "fetch_day", _fetch_with_bad_days(bad))
    with pytest.raises(cea_re.TotalsError, match="3 reports"):
        job.ingest(tmp_path, days=5, today=date(2026, 12, 10))


def test_two_bad_totals_days_are_skipped(tmp_path, monkeypatch):
    bad = {date(2026, 12, 7), date(2026, 12, 6)}
    monkeypatch.setattr(job.cea_re, "fetch_day", _fetch_with_bad_days(bad))
    truth, _, unverified = job.ingest(tmp_path, days=5, today=date(2026, 12, 10))
    assert set(truth["date"]) == {"2026-12-08", "2026-12-09"} and len(unverified) == 2
