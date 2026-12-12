"""Train on Jul 2019 - Dec 2024, test on Jan - Dec 2025 (IMD weather in the
panel ends Dec 2025). Compare: unanchored model, model anchored on demand
two days earlier, and same-weekday-last-week persistence.

    python -m services.research.demand_backtest.run --out out
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from data.sources import re_fused
from features.accuracy import nmae, skill
from features.demand import design_matrix, fit, predict
from services.research.backtest import STATE_NAMES, match_state

TRAIN = ("2019-07-01", "2024-12-31")
TEST = ("2025-01-01", "2025-12-31")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    ap.add_argument("--raw", default="raw")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    panel = re_fused.load_panel(re_fused.download_panel(Path(args.raw)))
    rows, coefs = [], {}
    for st, names in STATE_NAMES.items():
        ent = match_state(panel["entity"], names)
        p = panel[panel.entity == ent].copy()
        p.index = pd.to_datetime(p["date"]).dt.normalize()
        p = p.sort_index()
        for target in ("dem_energy_met_gwh", "dem_max_demand_mw"):
            y = p[target].astype(float)
            base = (p.wx_tmax_c, p.wx_cdd24, p.wx_rain_mm.fillna(0))
            for variant, anchor in (("unanchored", None), ("anchored_d2", y.shift(2))):
                x = design_matrix(p.index, *base, anchor=anchor)
                c = fit(x.loc[TRAIN[0]:TRAIN[1]], y.loc[TRAIN[0]:TRAIN[1]])
                f = predict(x, c)
                t = slice(*TEST)
                e = nmae(y[t], f[t])
                bias = float((f[t] - y[t]).mean() / y[t].mean())
                pers = nmae(y[t], y.shift(7)[t])
                rows.append({"state": st, "target": target, "variant": variant, "nmae": round(e, 4), "bias": round(bias, 4),
                             "nmae_last_week": round(pers, 4), "skill_vs_last_week": round(skill(e, pers), 3)})
                coefs[f"{st}:{target}:{variant}"] = c.round(6).to_dict()
    df = pd.DataFrame(rows)
    df.to_csv(out / "scores.csv", index=False)
    (out / "coefficients.json").write_text(json.dumps(coefs, indent=2))
    print(df.to_string(index=False))
    assert np.isfinite(df.nmae).all()


if __name__ == "__main__":
    main()
