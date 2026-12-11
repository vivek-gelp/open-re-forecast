"""Parse CEA's Daily Renewable Generation Report (xlsx) into state-day rows.

Two sheets are read:
- "Generation": all RE in the state's geography, including central (ISGS) plants.
- "State-Wise": the state control area only (ISGS plants excluded).
Each sheet is checked against its own totals: wind + solar + others = total for
every row, states add up to their region row, and regions add up to All India.
A mismatch raises TotalsError (a kind of ParseError); any other ParseError means
the format changed.
A workbook in another layout (some days are published as one flat sheet with no
totals) raises LayoutError: it cannot be checked, so it is never used.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path

import openpyxl

from .states import state_code

SOURCE_ID = "cea_daily_re"
SHEETS = {"Generation": "geographic", "State-Wise": "state_control_area"}
TOL_MU = 0.06  # rounding: values are printed to 0.01 MU


class ParseError(ValueError):
    pass


class TotalsError(ParseError):
    """The report's own figures don't add up (a row, a region or All India). The day can't be trusted."""


class LayoutError(ParseError):
    """Not the two-sheet layout with totals: the file cannot be checked, so it is skipped."""


def _english(label) -> str:
    """'राजस्थान / Rajasthan' -> 'Rajasthan'; 'उत्तरी क्षेत्र/Northern Region' -> 'Northern Region'."""
    s = str(label or "").replace("​", "").strip()
    parts = [p.strip() for p in s.split("/")]
    eng = [p for p in parts if re.search(r"[A-Za-z]", p)]
    return " / ".join(eng) if eng else s


def _report_date(text) -> date:
    if isinstance(text, datetime):
        return text.date()
    for fmt in ("%d-%B-%y", "%d-%b-%y", "%d-%B-%Y"):
        try:
            return datetime.strptime(str(text).strip(), fmt).date()
        except ValueError:
            pass
    raise ParseError(f"cannot read report date from {text!r}")


def _sheet(ws, kind: str) -> tuple[date, list[dict]]:
    rows = [list(r) for r in ws.iter_rows(values_only=True)]
    hdr = next((i for i, r in enumerate(rows) if r and "State" in str(r[0] or "") and "Region" in str(r[0] or "")), None)
    if hdr is None:
        raise ParseError(f"{ws.title}: no 'State' header row")
    day = _report_date(rows[hdr][1])
    sub = [str(c or "") for c in rows[hdr + 1]]
    col = {}
    for key, pat in (("wind_mu", "Wind"), ("solar_mu", "Solar"), ("other_re_mu", "Others"), ("total_re_mu", "Total")):
        hits = [j for j, c in enumerate(sub) if pat in c]
        if not hits:
            raise ParseError(f"{ws.title}: no '{pat}' column in {sub}")
        col[key] = hits[0]  # first block is the day; the second is month-to-date
    out = []
    for r in rows[hdr + 2:]:
        if not r or r[0] is None:
            continue
        name = _english(r[0])
        if all(c is None or str(c).strip() == "" for c in r[1:max(col.values()) + 1]):
            continue  # a wholly blank row is missing data, not zeros; the totals checks then decide
        try:
            vals = {k: float(r[j] or 0) for k, j in col.items()}
        except (TypeError, ValueError) as exc:
            raise ParseError(f"{ws.title}: non-numeric value in row {name!r}: {r}") from exc
        if min(vals.values()) < 0:
            raise ParseError(f"{ws.title}: negative energy in row {name!r}")
        level = "india" if name == "All India" else "region" if name.endswith("Region") else "state"
        code = state_code(name) if level == "state" else None
        out.append({"name": name, "state_code": code, "level": level, "basis": kind, **vals})
    return day, out


def _check(rows: list[dict], sheet: str) -> None:
    for r in rows:
        parts = r["wind_mu"] + r["solar_mu"] + r["other_re_mu"]
        if abs(parts - r["total_re_mu"]) > TOL_MU:
            raise TotalsError(f"{sheet}: {r['name']} wind+solar+others {parts:.2f} != total {r['total_re_mu']:.2f}")
    states, regions = [], []
    for r in rows:
        if r["level"] == "state":
            states.append(r)
        elif r["level"] == "region":
            got = sum(s["total_re_mu"] for s in states)
            if abs(got - r["total_re_mu"]) > TOL_MU * max(1, len(states)):
                raise TotalsError(f"{sheet}: states of {r['name']} add to {got:.2f}, report says {r['total_re_mu']:.2f}")
            regions.append(r)
            states = []
        elif r["level"] == "india":
            got = sum(g["total_re_mu"] for g in regions)
            if abs(got - r["total_re_mu"]) > TOL_MU * 6:
                raise TotalsError(f"{sheet}: regions add to {got:.2f}, All India says {r['total_re_mu']:.2f}")
    if len(regions) != 5 or not any(r["level"] == "india" for r in rows):
        raise ParseError(f"{sheet}: expected 5 regions and an All India row, got {len(regions)} regions")
    n_states = sum(r["level"] == "state" for r in rows)
    if not 30 <= n_states <= 45:
        raise ParseError(f"{sheet}: {n_states} state rows, expected 30-45")


def parse_report(path: str | Path, url: str | None = None, fetched_at: str | None = None,
                 expect_date: date | None = None) -> list[dict]:
    """State-day rows from both sheets, each with country_code, source_id and as_of (the report day).

    With expect_date, a report that prints a different day raises ParseError.
    """
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    missing = [s for s in SHEETS if s not in wb.sheetnames]
    if missing:
        hint = " (flat layout, no totals to check)" if wb.sheetnames == ["Sheet1"] else ""
        raise LayoutError(f"sheets missing: {missing}; found {wb.sheetnames}{hint}")
    out, days = [], set()
    for sheet, kind in SHEETS.items():
        day, rows = _sheet(wb[sheet], kind)
        _check(rows, sheet)
        days.add(day)
        for r in rows:
            out.append({"country_code": "IND", "source_id": SOURCE_ID, "as_of": day.isoformat(), "date": day.isoformat(),
                        "source_url": url, "fetched_at": fetched_at, **r})
    if len(days) != 1:
        raise ParseError(f"sheets disagree on the report date: {sorted(days)}")
    if expect_date is not None and days != {expect_date}:
        raise ParseError(f"asked for {expect_date}, report prints {sorted(days)}")
    return out
