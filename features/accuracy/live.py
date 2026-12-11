"""Score the live forecast against daily truth: the public daily accuracy numbers.

Day-ahead means: for target day D (IST), the newest forecast issued on D-1 (IST).
D+2 means the newest issued on D-2. Older forecasts never stand in for a horizon. The persistence baseline is the
truth two days earlier (D-2), because truth for D-1 is not published in time.
"""
from __future__ import annotations

import pandas as pd

from .metrics import nmae, skill

IST = "Asia/Kolkata"
HORIZONS = {"day_ahead": 1, "d_plus_2": 2}


def forecast_table(history: list[dict]) -> pd.DataFrame:
    """One row per (issue, state, target day) with solar/wind GWh and model_version."""
    rows = []
    for f in history:
        issued = pd.Timestamp(f["issue_time"]).tz_convert(IST)
        for code, st in f.get("states", {}).items():
            for d in st.get("days", []):
                rows.append({"issue_time": issued, "state_code": code, "date": pd.Timestamp(d["date"]).date(),
                             "solar_gwh": float(d["solar_gwh"]), "wind_gwh": float(d["wind_gwh"]),
                             "model_version": f.get("model_version")})
    return pd.DataFrame(rows)


def pick(fc: pd.DataFrame, horizon: str) -> pd.DataFrame:
    """For each state and day, the newest forecast issued on the horizon's issue day (IST)."""
    lead = HORIZONS[horizon]
    if fc.empty:
        return fc
    cutoff = pd.to_datetime(fc["date"]).dt.tz_localize(IST) - pd.Timedelta(days=lead - 1)
    ok = fc[(fc["issue_time"] < cutoff) & (fc["issue_time"] >= cutoff - pd.Timedelta(days=1))]
    return ok.sort_values("issue_time").groupby(["state_code", "date"], as_index=False).last()


def daily_scores(history: list[dict], truth: pd.DataFrame) -> dict:
    """truth columns: state_code, date (datetime.date), solar_mu, wind_mu, source_id, basis.

    Returns {"days": [...per state/day/horizon...], "summary": [...per state/horizon/tech...]}.
    1 MU = 1 GWh. Days without both a forecast and truth are left out, never counted as zero.
    """
    fc = forecast_table(history)
    t = truth.copy()
    t["date"] = pd.to_datetime(t["date"]).dt.date
    t = t.set_index(["state_code", "date"]).sort_index()
    days, summary = [], []
    for horizon in HORIZONS:
        p = pick(fc, horizon)
        if p.empty:
            continue
        j = p.join(t, on=["state_code", "date"], how="inner")
        for _, r in j.iterrows():
            prev = (r["state_code"], r["date"] - pd.Timedelta(days=2))
            pers = t.loc[prev] if prev in t.index else None
            days.append({
                "state_code": r["state_code"], "date": r["date"].isoformat(), "horizon": horizon,
                "issue_time": r["issue_time"].isoformat(), "model_version": r["model_version"],
                "solar_fc": round(r["solar_gwh"], 2), "solar_actual": r["solar_mu"],
                "wind_fc": round(r["wind_gwh"], 2), "wind_actual": r["wind_mu"],
                "solar_persist": None if pers is None else pers["solar_mu"],
                "wind_persist": None if pers is None else pers["wind_mu"],
                "truth_source": r["source_id"], "truth_basis": r["basis"],
            })
    d = pd.DataFrame(days)
    if d.empty:
        return {"days": [], "summary": []}
    for (code, horizon), g in d.groupby(["state_code", "horizon"]):
        for tech in ("solar", "wind", "re"):
            if tech == "re":
                a = g["solar_actual"] + g["wind_actual"]
                f = g["solar_fc"] + g["wind_fc"]
                pp = g["solar_persist"].astype(float) + g["wind_persist"].astype(float)
            else:
                a, f, pp = g[f"{tech}_actual"], g[f"{tech}_fc"], g[f"{tech}_persist"].astype(float)
            e, ep = nmae(a, f), nmae(a, pp)
            summary.append({"state_code": code, "horizon": horizon, "tech": tech, "n_days": int(len(g)),
                            "nmae": None if pd.isna(e) else round(e, 4),
                            "nmae_persistence": None if pd.isna(ep) else round(ep, 4),
                            "skill_vs_persistence": None if pd.isna(e) or pd.isna(ep) else round(skill(e, ep), 3),
                            "first_day": min(g["date"]), "last_day": max(g["date"])})
    return {"days": days, "summary": summary}
