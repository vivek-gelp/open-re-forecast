import importlib.util
import json
from datetime import date
from pathlib import Path

spec = importlib.util.spec_from_file_location("gi_pc", Path(__file__).parent / "fetch_and_upload.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_urls_follow_grid_india_layout():
    xls, pdf = m.candidate_urls(date(2026, 12, 9))
    assert xls == ("https://report.grid-india.in/ReportData/Daily%20Report/PSP%20Report/2026-2027/"
                   "December%202026/09.12.26_NLDC_PSP.xls")
    assert pdf.endswith("09.12.26_NLDC_PSP.pdf")
    assert m.fy_folder(date(2027, 3, 31)) == "2026-2027" and m.fy_folder(date(2027, 4, 1)) == "2027-2028"
    assert m.repo_path(date(2026, 12, 9), "x.xls") == "grid_india/psp/2026/12/x.xls"


class _Resp:
    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_download_keeps_raw_and_manifest_and_skips_html(tmp_path, monkeypatch):
    calls = []

    def fake_get(url, *a, **k):
        calls.append(url)
        return _Resp(b"<!DOCTYPE html><p>error</p>" if url.endswith(".xls") else b"%PDF-1.7 report")

    monkeypatch.setattr(m, "_get", fake_get)
    out, meta = m.download(date(2026, 12, 9), tmp_path)
    assert out.name == "09.12.26_NLDC_PSP.pdf" and out.read_bytes() == b"%PDF-1.7 report"
    saved = json.loads(out.with_suffix(".pdf.json").read_text())
    assert saved["sha256"] == meta["sha256"] and saved["country_code"] == "IND" and saved["source_id"] == "grid_india_psp"
    assert len(calls) == 2


def test_user_agent_is_honest():
    assert "Mozilla" not in m.UA and "open-re-forecast" in m.UA


def test_run_uploads_only_new_files(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "HOME", tmp_path)
    monkeypatch.setenv("GH_TRUTH_TOKEN", "t")

    def fake_download(d, raw):
        if d.day == 8:
            return None  # not published
        p = tmp_path / f"{d.day}.xls"
        p.write_bytes(b"x")
        return p, {"file": f"{d.day}.xls", "size": 1}

    puts = []
    monkeypatch.setattr(m, "download", fake_download)
    monkeypatch.setattr(m, "uploaded", lambda tok, p: p.endswith("/7.xls"))  # the 7th is already there
    monkeypatch.setattr(m, "upload", lambda tok, p, c, msg: puts.append(p))
    assert m.run(3, True, today=date(2026, 12, 10)) == 0
    assert puts == ["grid_india/psp/2026/12/9.xls", "grid_india/psp/2026/12/9.xls.json"]
    assert "missing=['2026-12-08']" in (tmp_path / "last_run.txt").read_text()


def test_run_refuses_upload_without_token(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "HOME", tmp_path)
    monkeypatch.delenv("GH_TRUTH_TOKEN", raising=False)
    assert m.run(1, True) == 2


def test_run_refuses_the_code_repo(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "HOME", tmp_path)
    monkeypatch.setattr(m, "REPO", "vivek-gelp/open-re-forecast")
    monkeypatch.setenv("GH_TRUTH_TOKEN", "t")
    assert m.run(1, True) == 2
