import json
import shutil
from datetime import date
from pathlib import Path

import pandas as pd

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
