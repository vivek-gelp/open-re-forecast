"""Download one CEA Daily Renewable Generation Report and keep it untouched with a manifest."""
from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime
from pathlib import Path

import requests

BASE = "https://gen-re.cea.gov.in/renewables/public/uploads/dailyReport/excel"
UA = {"User-Agent": "open-re-forecast/1.0 (public forecast accuracy score)"}


def report_url(d: date) -> str:
    return f"{BASE}/Report-{d:%Y-%m-%d}.xlsx"


def fetch_day(d: date, raw_dir: str | Path) -> tuple[Path, dict] | None:
    """Saves raw_dir/cea_re/YYYY/MM/Report-<date>.xlsx and .json manifest; None if not published (404)."""
    url = report_url(d)
    out = Path(raw_dir) / "cea_re" / f"{d:%Y}" / f"{d:%m}" / f"Report-{d:%Y-%m-%d}.xlsx"
    man = out.with_suffix(".xlsx.json")
    if out.exists() and man.exists():
        return out, json.loads(man.read_text())
    r = requests.get(url, headers=UA, timeout=60)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    if not r.content.startswith(b"PK"):
        raise ValueError(f"{url} did not return an xlsx (got {r.headers.get('content-type')})")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(r.content)
    meta = {"source_id": "cea_daily_re", "country_code": "IND", "report_date": d.isoformat(), "url": url,
            "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"), "size": len(r.content),
            "sha256": hashlib.sha256(r.content).hexdigest()}
    man.write_text(json.dumps(meta, indent=2))
    return out, meta
