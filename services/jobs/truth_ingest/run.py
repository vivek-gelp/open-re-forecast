"""Daily truth ingest and live scoring (runs in GitHub Actions on main).

1. Fetch the CEA daily RE report for each of the last N days (raw kept untouched
   with a manifest), parse it with the report's own totals checks, and upsert the
   state rows into truth/clean/cea_re.csv.
2. Score every forecast in forecast/history/ (minus those in
   forecast/EXCLUDE_FROM_SCORING.md) against that truth, day-ahead and D+2.
3. Write scores/latest.json. It is marked published only when PUBLISH_BASIS is set,
   that is, once the basis check has shown which CEA basis matches Grid-India PSP.

All paths are inside a checkout of the live-data branch (--data).
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pandas as pd

from data.sources import cea_re
from features.accuracy import daily_scores

PUBLISH_BASIS: str | None = "geographic"  # matches RE-FUSED exactly (docs/decisions/0013)
STATES = ("IN-RJ", "IN-GJ", "IN-TN")
MAX_BAD_TOTALS = 3  # this many reports in the window failing their totals stops the run (decision 0014)
CLEAN_COLS = ["state_code", "date", "basis", "solar_mu", "wind_mu", "other_re_mu", "total_re_mu",
              "country_code", "source_id", "as_of", "source_url", "fetched_at"]


def ingest(data: Path, days: int, today: date) -> tuple[pd.DataFrame, list[str], list[dict]]:
    """Fetch, check and store the last `days` reports. Returns (truth, missing days, unverified days).

    A report in a layout without totals, or whose own totals don't add up, is kept raw but
    not used, and listed as unverified (decision 0014). If 3 or more reports in the window,
    or every fetched report, fail their totals, the run stops: that points to a format change.
    Any other parse error (unknown state, wrong date, missing column) stops the run.
    """
    raw = data / "truth" / "raw"
    clean_path = data / "truth" / "clean" / "cea_re.csv"
    old = pd.read_csv(clean_path, dtype={"date": str}) if clean_path.exists() else pd.DataFrame(columns=CLEAN_COLS)
    new, missing, unverified = [], [], []
    bad_totals, verified = [], 0
    for k in range(1, days + 1):
        d = today - timedelta(days=k)
        got = cea_re.fetch_day(d, raw)
        if got is None:
            missing.append(d.isoformat())
            continue
        path, meta = got
        try:
            rows = cea_re.parse_report(path, url=meta["url"], fetched_at=meta["fetched_at"], expect_date=d)
        except cea_re.LayoutError as e:
            unverified.append({"date": d.isoformat(), "reason": str(e)})
            continue
        except cea_re.TotalsError as e:
            unverified.append({"date": d.isoformat(), "reason": str(e)})
            bad_totals.append(e)
            continue
        verified += 1
        for r in rows:
            if r["level"] == "state":
                new.append({c: r.get(c) for c in CLEAN_COLS})
    if len(bad_totals) >= MAX_BAD_TOTALS:
        raise cea_re.TotalsError(f"{len(bad_totals)} reports in the window fail their own totals "
                                 f"(limit {MAX_BAD_TOTALS - 1}); the format may have changed. First: {bad_totals[0]}")
    if bad_totals and not verified:
        raise bad_totals[0]
    if new:
        fresh = pd.DataFrame(new)
        fresh["date"] = fresh["date"].astype(str)
        num = ["solar_mu", "wind_mu", "other_re_mu", "total_re_mu"]
        keys = ["state_code", "date", "basis"]
        # IN-DH can print as two rows: add them up within this parse only
        fresh = fresh.groupby(keys, as_index=False).agg({**{c: "sum" for c in num},
                                                         **{c: "last" for c in CLEAN_COLS if c not in num + keys}})
        if fresh[num].lt(0).any().any() or (fresh["total_re_mu"] > 2000).any():
            raise ValueError("truth out of range (negative, or > 2000 MU for one state-day)")
        # a re-fetched day replaces what was stored for that day and source, never adds to it
        redo = set(fresh["date"])
        old["date"] = old["date"].astype(str)
        keep = old[~(old["date"].isin(redo) & old["source_id"].eq(fresh["source_id"].iloc[0]))]
        merged = pd.concat([keep, fresh], ignore_index=True) if len(keep) else fresh
        clean_path.parent.mkdir(parents=True, exist_ok=True)
        merged[CLEAN_COLS].sort_values(keys).to_csv(clean_path, index=False)
        old = merged
    return old, missing, unverified


def excluded(data: Path) -> set[str]:
    p = data / "forecast" / "EXCLUDE_FROM_SCORING.md"
    return set(re.findall(r"forecast/history/(\S+?\.json)", p.read_text())) if p.exists() else set()


def run(data: Path, days: int, today: date, basis: str | None) -> dict:
    truth, missing, unverified = ingest(data, days, today)
    skip = excluded(data)
    history = [json.loads(p.read_text()) for p in sorted((data / "forecast" / "history").glob("*.json")) if p.name not in skip]
    t = truth.copy()
    t["date"] = pd.to_datetime(t["date"]).dt.date
    t = t[t["state_code"].isin(STATES)]
    by_basis = {b: daily_scores(history, t[t["basis"] == b]) for b in ("geographic", "state_control_area")}
    out = {
        "contract": "scores/v1", "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "published": basis is not None, "basis": basis,
        "truth": {"source_id": "cea_daily_re", "name": "CEA Daily Renewable Generation Report",
                  "attribution": "Actuals: Central Electricity Authority (CEA), derived figures",
                  "last_day": None if t.empty else max(t["date"]).isoformat(), "missing_recent_days": missing,
                  "unverified_days": unverified},
        "forecasts_scored": len(history), "forecasts_excluded": sorted(skip),
        "live_since": live_since(history),
        "note": ("These are the official daily figures from CEA, used until Grid-India's own feed is connected. "
                 "The simple baseline uses actuals from two days before, which a forecast two days ahead could not "
                 "have seen, so that comparison is harder on our forecast than it should be."),
        "scores": by_basis[basis] if basis else None,
        "unpublished_by_basis": None if basis else by_basis,
    }
    dest = data / "scores" / "latest.json"  # full, stays on the private live-data branch
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=1, default=str))
    (data / "scores" / "public.json").write_text(json.dumps(public_view(out), indent=1, default=str))
    return out


def live_since(history: list[dict]) -> str | None:
    """IST date of the first kept live forecast (the page says when live forecasting started)."""
    times = [pd.Timestamp(h["issue_time"]) for h in history if h.get("issue_time")]
    return min(times).tz_convert("Asia/Kolkata").date().isoformat() if times else None


def public_view(out: dict) -> dict:
    """What the site may show.

    Until a basis is published, no forecast or actual numbers at all. Once published, only the
    per-state summary (error ratios and day counts): CEA figures may be published as derived
    numbers with attribution only, so the printed daily actuals never leave live-data.
    """
    pub = {k: out.get(k) for k in ("contract", "generated_at", "published", "basis", "truth", "note", "live_since")}
    if out["published"]:
        pub["scores"] = {"summary": out["scores"]["summary"]}
    else:
        ub = out["unpublished_by_basis"] or {}
        pub["matched_forecast_days"] = max((len((v or {}).get("days", [])) for v in ub.values()), default=0)
    return pub


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, help="checkout of the live-data branch")
    ap.add_argument("--days", type=int, default=10)
    a = ap.parse_args()
    out = run(Path(a.data), a.days, datetime.now(UTC).date(), PUBLISH_BASIS)
    print(json.dumps({k: out[k] for k in ("published", "basis", "truth", "forecasts_scored")}, indent=1))


if __name__ == "__main__":
    main()
