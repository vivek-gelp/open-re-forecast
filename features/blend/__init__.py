"""Blend several weather-model forecasts into one, weighted by each model's recent error."""
from .weights import equal_blend, inverse_error_blend

__all__ = ["equal_blend", "inverse_error_blend"]
