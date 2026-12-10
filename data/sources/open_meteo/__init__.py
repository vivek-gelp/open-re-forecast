"""Open-Meteo archived forecasts. RESEARCH/BACKTEST ONLY: free tier is non-commercial."""
from .client import day_ahead_hourly, satellite_15min

__all__ = ["day_ahead_hourly", "satellite_15min"]
