import shutil
from datetime import date
from pathlib import Path

import openpyxl
import pytest

from data.sources.cea_re import ParseError, parse_report, report_url

S = Path(__file__).parent / "samples"


def _row(rows, name, basis):
    return next(r for r in rows if r["name"] == name and r["basis"] == basis)


def test_parses_real_report_and_matches_printed_values():
    rows = parse_report(S / "Report-2026-12-09.xlsx", url="u", fetched_at="t")
    rj = _row(rows, "Rajasthan", "geographic")
    assert (rj["wind_mu"], rj["solar_mu"], rj["total_re_mu"]) == (6.31, 159.4, 168.56)
    assert _row(rows, "Rajasthan", "state_control_area")["solar_mu"] == 34.76
    assert _row(rows, "Gujarat", "geographic")["wind_mu"] == 27.16
    tn = _row(rows, "Tamil Nadu", "geographic")
    assert (tn["wind_mu"], tn["solar_mu"]) == (69.14, 58.76)
    assert _row(rows, "All India", "geographic")["total_re_mu"] == 774.05
    assert all(r["country_code"] == "IND" and r["source_id"] == "cea_daily_re" and r["as_of"] == "2026-12-09" for r in rows)
    assert {r["level"] for r in rows} == {"state", "region", "india"}


@pytest.mark.parametrize("name,day", [("Report-2026-12-08.xlsx", "2026-12-08"), ("Report-2026-05-24.xlsx", "2026-05-24")])
def test_other_days_parse(name, day):
    rows = parse_report(S / name)
    assert rows[0]["date"] == day
    assert _row(rows, "Gujarat", "geographic")["total_re_mu"] > 0


def test_mismatch_with_own_totals_stops(tmp_path):
    p = tmp_path / "bad.xlsx"
    shutil.copy(S / "Report-2026-12-09.xlsx", p)
    wb = openpyxl.load_workbook(p)
    ws = wb["Generation"]
    for row in ws.iter_rows():
        if "Rajasthan" in str(row[0].value):
            row[2].value = 200.0  # solar no longer adds up to the printed total
    wb.save(p)
    with pytest.raises(ParseError, match="Rajasthan"):
        parse_report(p)


def test_missing_sheet_stops(tmp_path):
    p = tmp_path / "bad.xlsx"
    shutil.copy(S / "Report-2026-12-09.xlsx", p)
    wb = openpyxl.load_workbook(p)
    del wb["State-Wise"]
    wb.save(p)
    with pytest.raises(ParseError, match="sheets missing"):
        parse_report(p)


def test_url():
    assert report_url(date(2026, 12, 9)).endswith("/dailyReport/excel/Report-2026-12-09.xlsx")


def test_fetch_keeps_raw_and_manifest(tmp_path, monkeypatch):
    from data.sources.cea_re import fetch

    body = (S / "Report-2026-12-09.xlsx").read_bytes()

    class R:
        status_code, content, headers = 200, body, {}

        def raise_for_status(self):
            pass

    monkeypatch.setattr(fetch.requests, "get", lambda *a, **k: R())
    out, meta = fetch.fetch_day(date(2026, 12, 9), tmp_path)
    assert out.read_bytes() == body and meta["size"] == len(body) and len(meta["sha256"]) == 64
    assert parse_report(out)[0]["as_of"] == "2026-12-09"

    class NotYet(R):
        status_code = 404

    monkeypatch.setattr(fetch.requests, "get", lambda *a, **k: NotYet())
    assert fetch.fetch_day(date(2026, 12, 10), tmp_path) is None
