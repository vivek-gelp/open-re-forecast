"""Daily state electricity demand forecast (energy met, GWh; peak MW)."""
from .live import daily_demand
from .model import design_matrix, fit, predict

__all__ = ["design_matrix", "fit", "predict", "daily_demand"]
