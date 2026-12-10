"""Which CEA basis matches RE-FUSED, the live forecast's calibration truth? (decision 0013)

Fetches CEA daily RE reports for a window that overlaps RE-FUSED (built from the CEA
daily report, ends 18 Nov 2025), parses both bases, and compares RJ/GJ/TN daily solar
and wind with RE-FUSED: mean ratio, mean absolute % difference, correlation.
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from data.sources import cea_re, re_fused

STATES = {"IN-RJ": ("Rajasthan", ["rajasthan", "rj"]), "IN-GJ": ("Gujarat", ["gujarat", "gj"]),
          "IN-TN": ("Tamil Nadu", ["tamil nadu", "tamilnadu", "tn"])}


def match(values: pd.Series, names: list[str]) -> str:
    vals = values.dropna().astype(str).unique()
    for v in vals:
        if v.strip().lower().replace("_", " ") in names:
            return v
    for v in vals:
        if names[0] in v.lower():
            return v
    raise KeyError(f"no entity for {names}")


def compare(cea: pd.DataFrame, ref: pd.DataFrame) -> list[dict]:
    out = []
    for code in STATES:
        for basis in ("geographic", "state_control_area"):
            c = cea[(cea.code == code) & (cea.basis == basis)].set_index("date")
            r = ref[ref.code == code].set_index("date")
            j = c.join(r, how="inner", lsuffix="_cea", rsuffix="_refused")
            for tech in ("solar", "wind"):
                a, b = j[f"{tech}_cea"], j[f"{tech}_refused"]
                ok = b > 0.5
                out.append({"state": code, "basis": basis, "tech": tech, "days": int(ok.sum()),
                            "mean_ratio_cea_over_refused": round(float((a[ok] / b[ok]).mean()), 3) if ok.any() else None,
                            "mape_pct": round(float(((a[ok] - b[ok]).abs() / b[ok]).mean() * 100), 1) if ok.any() else None,
                            "corr": round(float(a[ok].corr(b[ok])), 3) if ok.sum() > 2 else None})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    ap.add_argument("--start", default="2025-10-01")
    ap.add_argument("--end", default="2025-11-15")
    a = ap.parse_args()
    out = Path(a.out)
    raw = out / "raw"
    rows, missing, unverified = [], [], []
    d, end = date.fromisoformat(a.start), date.fromisoformat(a.end)
    while d <= end:
        got = None
        for _ in range(3):  # gen-re.cea.gov.in drops connections now and then
            try:
                got = cea_re.fetch_day(d, raw)
                break
            except OSError:  # requests.ConnectionError is an OSError
                time.sleep(20)
        if got is None:
            missing.append(d.isoformat())
        else:
            try:
                parsed = cea_re.parse_report(got[0], expect_date=d)
            except cea_re.ParseError as e:  # research run: record days that fail their own checks, keep going
                unverified.append({"date": d.isoformat(), "reason": str(e)})
                parsed = []
            for r in parsed:
                for code, (name, _) in STATES.items():
                    if r["name"] == name and r["level"] == "state":
                        rows.append({"code": code, "basis": r["basis"], "date": pd.Timestamp(r["date"]),
                                     "solar": r["solar_mu"], "wind": r["wind_mu"]})
        d += timedelta(days=1)
    cea = pd.DataFrame(rows)
    dest = re_fused.download_panel(raw)
    panel = re_fused.load_panel(dest)
    cols = re_fused.pick_columns(panel)
    refs = []
    for code, (_, names) in STATES.items():
        ent = match(panel[cols["state"]], names)
        p = panel[panel[cols["state"]] == ent]
        refs.append(pd.DataFrame({"code": code, "date": pd.to_datetime(p[cols["date"]]).dt.tz_localize(None).dt.normalize(),
                                  "solar": p[cols["solar"]].astype(float), "wind": p[cols["wind"]].astype(float)}))
    ref = pd.concat(refs)
    res = {"window": [a.start, a.end], "cea_missing_days": missing, "cea_failed_check_days": unverified,
           "refused_units_column": [cols["solar"], cols["wind"]],
           "comparison": compare(cea, ref)}
    (out / "basis_check.json").write_text(json.dumps(res, indent=2))
    for r in res["comparison"]:
        print(r)


if __name__ == "__main__":
    main()
