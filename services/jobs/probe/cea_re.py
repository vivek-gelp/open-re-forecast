"""Probe CEA's daily renewable report and NPP daily generation files from Actions.

Finds the API behind cea.nic.in/reports/external/daily-renewable (a JS page) by
scanning its scripts for /api/ paths, tries the likely ones for recent dates, and
saves NPP dgr2/dgr17 (station and fuel-wise generation) samples.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import requests

from services.jobs.probe.run import UA, get


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    out = Path(ap.parse_args().out)
    s = out / "samples"
    s.mkdir(parents=True, exist_ok=True)
    res = {}
    base = "https://cea.nic.in"
    page = base + "/reports/external/daily-renewable?lang=en"
    res["cea_daily_renewable"] = get(page, s, "cea_daily_renewable.html", headers=UA)
    html = (s / "cea_daily_renewable.html").read_text(errors="ignore") if (s / "cea_daily_renewable.html").exists() else ""
    scripts = sorted(set(re.findall(r'src="([^"]+\.js[^"]*)"', html)))
    res["scripts"] = scripts
    api_paths = set(re.findall(r'["\'](/api/[A-Za-z0-9_\-/{}.]+)', html))
    for i, src in enumerate(scripts[:25]):
        url = src if src.startswith("http") else base + ("" if src.startswith("/") else "/") + src
        try:
            js = requests.get(url, headers=UA, timeout=60).text
            found = set(re.findall(r'["\'`](/?api/[A-Za-z0-9_\-/${}.]+)', js))
            if found or "renew" in js.lower():
                (s / f"cea_js_{i}.txt").write_text("\n".join(sorted(found)) + "\n---\n" + "\n".join(
                    js[max(0, m.start() - 200):m.end() + 300] for m in re.finditer(r"(?i)renewable", js))[:200_000])
            api_paths |= found
        except Exception as exc:  # noqa: BLE001
            res[f"script_err_{i}"] = repr(exc)[:200]
    res["api_paths"] = sorted(api_paths)
    days = [(datetime.now(UTC) - timedelta(days=k)).date() for k in (1, 2, 3)]
    tried = {}
    for p in sorted(api_paths):
        if "renew" not in p.lower():
            continue
        for d in days:
            for fmt in ("%Y-%m-%d", "%d-%m-%Y"):
                url = base + "/" + p.lstrip("/").replace("${", "{").split("{")[0] + d.strftime(fmt)
                tried[url] = get(url, s, f"cea_api_{len(tried)}.bin", headers=UA)
    res["tried"] = tried
    for d in days[:2]:
        for n in (2, 17):
            name = f"dgr{n}-{d:%Y-%m-%d}.xls"
            res[name] = get(f"https://npp.gov.in/public-reports/cea/daily/dgr/{d:%d-%m-%Y}/{name}", s, name, headers=UA)
    for d in days + [(datetime.now(UTC) - timedelta(days=k)).date() for k in (30, 200)]:
        for kind, ext in (("excel", "xlsx"), ("pdf", "pdf")):
            name = f"Report-{d:%Y-%m-%d}.{ext}"
            url = f"https://gen-re.cea.gov.in/renewables/public/uploads/dailyReport/{kind}/{name}"
            res[f"cea_re_{name}"] = get(url, s, f"cea_re_{name}", headers=UA)
    (out / "probe_cea.json").write_text(json.dumps(res, indent=2, default=str))
    print(json.dumps({k: v for k, v in res.items() if k != "tried"}, indent=1, default=str)[:4000])


if __name__ == "__main__":
    main()
