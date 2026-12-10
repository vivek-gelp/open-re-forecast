"""Turn model interval data at points into 15-min series (IST) for solar and wind."""
from .blocks import to_15min

__all__ = ["to_15min"]
