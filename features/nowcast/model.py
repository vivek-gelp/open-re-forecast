"""Nowcast v0.

k(t) = satellite GHI / clear-sky GHI. Forecast for t+h issued at t:
  nowcast = k(t) * clearsky(t+h)                         (persistence of cloudiness)
  blend   = w(h) * nowcast + (1 - w(h)) * NWP(t+h),  w(h) = exp(-h / tau)
tau is fitted on a development period. Cloud-motion (advection) is the
next version; this one sets the baseline it must beat.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def clear_sky_index(ghi: pd.Series, clearsky: pd.Series, min_cs: float = 50.0) -> pd.Series:
    k = (ghi / clearsky).where(clearsky > min_cs)
    return k.clip(0, 1.2)


def persistence_nowcast(k: pd.Series, clearsky: pd.Series, steps: int) -> pd.Series:
    """Forecast valid at t, issued `steps` blocks earlier: k(t - steps) * clearsky(t)."""
    return (k.shift(steps) * clearsky).fillna(0.0).where(clearsky > 0, 0.0)


def blend_weight(lead_h: float, tau_h: float) -> float:
    return float(np.exp(-lead_h / tau_h))


def ramp_events(series: pd.Series, capacity: float, threshold: float = 0.15, window: int = 4) -> pd.Series:
    """True at t when |x(t) - x(t - window)| > threshold * capacity (window in blocks)."""
    return (series - series.shift(window)).abs() > threshold * capacity
