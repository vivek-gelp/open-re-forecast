"""Probe live data hosts from GitHub Actions and keep small raw samples.

Checks ECMWF open data (IFS, AIFS), NOAA GFS (NOMADS grib filter), DWD ICON,
CEA daily RE report pages, Grid-India (plain and browser user agent), NPP,
and Open-Meteo satellite radiation. Saves samples under out/samples/ for
writing parsers and tests.
"""
from __future__ import annotations

import argparse
import json
import re
import traceback
from datetime import UTC, datetime, timedelta
from pathlib import Path

import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}


def get(url, out, name, headers=None, max_bytes=30_000_000, **kw):
    rec = {"url": url}
    try:
        r = requests.get(url, headers=headers or {}, timeout=60, stream=True, **kw)
        rec.update(status=r.status_code, ctype=r.headers.get("content-type"))
        data = r.raw.read(max_bytes, decode_content=True)
        rec["bytes"] = len(data)
        (out / name).write_bytes(data)
    except Exception as exc:  # noqa: BLE001
        rec["error"] = repr(exc)[:300]
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    args = ap.parse_args()
    out = Path(args.out)
    s = out / "samples"
    s.mkdir(parents=True, exist_ok=True)
    res = {}
    now = datetime.now(UTC)
    run = (now - timedelta(hours=8)).replace(minute=0, second=0, microsecond=0)
    run = run.replace(hour=(run.hour // 6) * 6)
    ymd, hh = run.strftime("%Y%m%d"), run.strftime("%H")

    res["gfs_filter"] = get(
        "https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p25_1hr.pl?"
        f"dir=%2Fgfs.{ymd}%2F{hh}%2Fatmos&file=gfs.t{hh}z.pgrb2.0p25.f024"
        "&var_DSWRF=on&var_TMP=on&var_UGRD=on&var_VGRD=on&lev_surface=on&lev_2_m_above_ground=on&lev_100_m_above_ground=on"
        "&subregion=&toplat=38&leftlon=66&rightlon=98&bottomlat=5", s, "gfs_f024.grib2")
    res["gfs_aws_listing"] = get(f"https://noaa-gfs-bdp-pds.s3.amazonaws.com/?list-type=2&prefix=gfs.{ymd}/{hh}/atmos/gfs.t{hh}z.pgrb2.0p25.f02&max-keys=5",
                                 s, "gfs_aws_listing.xml")
    try:
        from ecmwf.opendata import Client
        for model in ("ifs", "aifs-single"):
            try:
                c = Client(source="ecmwf", model=model, resol="0p25")
                tgt = s / f"ecmwf_{model}_ssrd.grib2"
                r = c.retrieve(step=[24], type="fc", param=["ssrd", "100u", "100v", "2t"], target=str(tgt))
                res[f"ecmwf_{model}"] = {"ok": True, "datetime": str(r.datetime), "bytes": tgt.stat().st_size}
            except Exception as exc:  # noqa: BLE001
                res[f"ecmwf_{model}"] = {"error": repr(exc)[:400]}
    except Exception:  # noqa: BLE001
        res["ecmwf_import"] = traceback.format_exc()[-400:]
    res["dwd_icon_listing"] = get("https://opendata.dwd.de/weather/nwp/icon/grib/00/aswdir_s/", s, "icon_listing.html")
    res["cea_re_page"] = get("https://cea.nic.in/renewable-generation-report/?lang=en", s, "cea_re_page.html", headers=UA)
    res["cea_daily_re"] = get("https://cea.nic.in/daily-renewable-generation-report/?lang=en", s, "cea_daily_re.html", headers=UA)
    for nm, url in {"gridindia_home": "https://grid-india.in/", "gridindia_psp": "https://grid-india.in/en/reports/daily-psp-report",
                    "gridindia_report": "https://report.grid-india.in/"}.items():
        res[nm + "_plain"] = get(url, s, nm + "_plain.html")
        res[nm + "_ua"] = get(url, s, nm + "_ua.html", headers=UA)
    for nm, url in {
        "sldc_gj": "https://www.sldcguj.com/", "sldc_gj_rt": "https://www.sldcguj.com/RealTimeData/RealTimeDemand.php",
        "sldc_rj": "https://sldc.rajasthan.gov.in/", "sldc_tn": "https://www.tnebsldc.org/", "sldc_ka": "https://kptclsldc.in/",
        "cea_api": "https://cea.nic.in/api-for-central-electricity-authority-data/?lang=en", "cea_home": "https://cea.nic.in/?lang=en",
        "iced": "https://iced.niti.gov.in/", "npp_reports": "https://npp.gov.in/publishedReports",
        "vidyut_pravah": "https://vidyutpravah.in/", "mnre": "https://mnre.gov.in/physical-progress/",
    }.items():
        res[nm] = get(url, s, nm + ".html", headers=UA)
    for nm, url in {"gi_cdn_psp_xls": "https://webcdn.grid-india.in/files/grdw/2026/12/09.12.26_NLDC_PSP_541.xls",
                    "gi_cdn_psp_pdf": "https://webcdn.grid-india.in/files/grdw/2026/12/09.12.26_NLDC_PSP_867.pdf",
                    "gi_webapi": "https://webapi.grid-india.in/api/v1/file"}.items():
        res[nm] = get(url, s, nm + url[-4:].replace("file", ".json"), headers=UA)
    res["npp"] = get("https://npp.gov.in/dashBoard/cp-map-dashboard", s, "npp.html", headers=UA)
    res["meritindia"] = get("https://meritindia.in/", s, "merit.html", headers=UA)
    res["om_satellite"] = get("https://satellite-api.open-meteo.com/v1/archive?latitude=27.5&longitude=71.9&hourly=shortwave_radiation"
                              "&start_date=2025-07-10&end_date=2025-07-11&models=satellite_radiation_seamless", s, "om_sat.json")
    for p in s.glob("*.html"):
        links = sorted(set(re.findall(r'href="([^"]+\.(?:pdf|xlsx?|csv|zip))"', p.read_text(errors="ignore"), re.I)))[:200]
        res.setdefault("links", {})[p.name] = links
    (out / "probe.json").write_text(json.dumps(res, indent=2))
    print(json.dumps({k: v for k, v in res.items() if k != "links"}, indent=2))


if __name__ == "__main__":
    main()
