"""Daily Grid-India PSP fetch, run on a computer in India (Grid-India refuses cloud servers).

Downloads the NLDC daily Power Supply Position report for each of the last N days,
keeps the file untouched on this computer, and uploads it with a manifest (URL,
fetch time, size, sha256) to the private data repo vivek-gelp/open-re-truth-raw, where GitHub Actions
parses and scores it. Standard library only: needs nothing but Python 3.10+.

    python fetch_and_upload.py                 # last 7 days, upload
    python fetch_and_upload.py --days 30       # backfill a month
    python fetch_and_upload.py --no-upload     # download only, to test

Upload needs GH_TRUTH_TOKEN in the environment: a fine-grained GitHub token for
the truth repo only (OPEN_RE_TRUTH_REPO), permission Contents: read and write.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

UTC = timezone.utc  # noqa: UP017 (Python 3.10 has no datetime.UTC)

BASE = "https://report.grid-india.in/ReportData"
REPO = os.environ.get("OPEN_RE_TRUTH_REPO", "vivek-gelp/open-re-truth-raw")  # private, data only
BRANCH = "main"  # of the data repo, which deploys nothing
UA = "open-re-forecast-truth/1.0 (daily PSP fetch for a public forecast accuracy score)"  # honest, not a browser
HOME = Path(os.environ.get("OPEN_RE_TRUTH_DIR", Path.home() / "open-re-truth"))


def fy_folder(d: date) -> str:
    """Indian financial year folder, e.g. 2026-2027 for 10 Dec 2026."""
    y = d.year if d.month >= 4 else d.year - 1
    return f"{y}-{y + 1}"


def candidate_urls(d: date) -> list[str]:
    """Report URLs for a day, .xls first then .pdf (path segments have spaces, so quote each)."""
    stem = d.strftime("%d.%m.%y") + "_NLDC_PSP"
    segs = ["Daily Report", "PSP Report", fy_folder(d), d.strftime("%B %Y")]
    return [f"{BASE}/" + "/".join(quote(s) for s in [*segs, f"{stem}.{ext}"]) for ext in ("xls", "pdf")]


def repo_path(d: date, filename: str) -> str:
    return f"grid_india/psp/{d:%Y}/{d:%m}/{filename}"


def _get(url: str, headers: dict | None = None, data: bytes | None = None, method: str | None = None, timeout: int = 60):
    req = urllib.request.Request(url, data=data, method=method, headers={"User-Agent": UA, **(headers or {})})
    return urllib.request.urlopen(req, timeout=timeout)


def download(d: date, raw_dir: Path) -> tuple[Path, dict] | None:
    """Fetch the first candidate that answers 200; None if the report is not published yet."""
    for url in candidate_urls(d):
        for attempt in range(3):
            try:
                with _get(url) as r:
                    body = r.read()
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    body = None
                    break
                if attempt == 2:
                    raise
            except (urllib.error.URLError, TimeoutError):
                if attempt == 2:
                    raise
            time.sleep(5)
        if not body:
            continue
        if body[:15].lower().startswith((b"<!doctype", b"<html")):
            continue  # an error page served with 200, not a report
        name = url.rsplit("/", 1)[1]
        out = raw_dir / f"{d:%Y}" / f"{d:%m}" / name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(body)
        meta = {"source_id": "grid_india_psp", "country_code": "IND", "report_date": d.isoformat(), "url": url,
                "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"), "size": len(body),
                "sha256": hashlib.sha256(body).hexdigest(), "file": name}
        out.with_suffix(out.suffix + ".json").write_text(json.dumps(meta, indent=2))
        return out, meta
    return None


def _gh(path: str, token: str, method: str = "GET", body: dict | None = None):
    url = f"https://api.github.com/repos/{REPO}/{path}"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    data = json.dumps(body).encode() if body is not None else None
    if data:
        headers["Content-Type"] = "application/json"
    try:
        with _get(url, headers, data, method) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def uploaded(token: str, path: str) -> bool:
    status, _ = _gh(f"contents/{quote(path)}?ref={BRANCH}", token)
    return status == 200


def upload(token: str, path: str, content: bytes, message: str) -> None:
    status, body = _gh(f"contents/{quote(path)}", token, "PUT",
                       {"message": message, "branch": BRANCH, "content": base64.b64encode(content).decode()})
    if status not in (200, 201):
        raise RuntimeError(f"upload of {path} failed: HTTP {status} {body.get('message', body)}")


def run(days: int, do_upload: bool, today: date | None = None) -> int:
    today = today or datetime.now(UTC).date()
    raw_dir = HOME / "raw"
    token = os.environ.get("GH_TRUTH_TOKEN", "")
    if do_upload and REPO.endswith("/open-re-forecast"):
        print("OPEN_RE_TRUTH_REPO names the code repo; raw files go only to the private data repo", file=sys.stderr)
        return 2
    if do_upload and not token:
        print("GH_TRUTH_TOKEN is not set; run with --no-upload to test the download only", file=sys.stderr)
        return 2
    got, missing = 0, []
    for k in range(1, days + 1):
        d = today - timedelta(days=k)
        res = download(d, raw_dir)
        if res is None:
            missing.append(d.isoformat())
            continue
        out, meta = res
        got += 1
        if do_upload:
            p = repo_path(d, meta["file"])
            if not uploaded(token, p):
                upload(token, p, out.read_bytes(), f"Grid-India PSP {d} ({meta['size']} bytes)")
                upload(token, p + ".json", json.dumps(meta, indent=2).encode(), f"manifest {d}")
                print(f"uploaded {p}")
            else:
                print(f"already on {BRANCH}: {p}")
    print(f"{got} report(s) fetched into {raw_dir}; not published yet or missing: {missing or 'none'}")
    (HOME / "last_run.txt").write_text(f"{datetime.now(UTC).isoformat(timespec='seconds')} fetched={got} missing={missing}\n")
    return 0 if got or days == 0 else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--days", type=int, default=7, help="how many past days to check (default 7)")
    ap.add_argument("--no-upload", action="store_true", help="download only")
    a = ap.parse_args(argv)
    return run(a.days, not a.no_upload)


if __name__ == "__main__":
    sys.exit(main())
