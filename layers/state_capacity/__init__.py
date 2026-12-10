"""Installed solar and wind capacity per state (MNRE), with source and as-of date."""
from pathlib import Path

import pandas as pd

_CSV = Path(__file__).with_name("capacity.csv")


def load() -> pd.DataFrame:
    df = pd.read_csv(_CSV)
    if df.capacity_mw.le(0).any() or df.duplicated(["state_code", "technology"]).any():
        raise ValueError("capacity.csv: non-positive or duplicate rows")
    return df


def capacity_mw(state_code: str, technology: str) -> float:
    df = load()
    return float(df[(df.state_code == state_code) & (df.technology == technology)].capacity_mw.iloc[0])


__all__ = ["load", "capacity_mw"]
