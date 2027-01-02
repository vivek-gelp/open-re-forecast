"""Turn model interval data at points into 15-min series (IST) for solar and wind."""
from .blocks import _clearsky, to_15min

__all__ = ["_clearsky", "to_15min"]
