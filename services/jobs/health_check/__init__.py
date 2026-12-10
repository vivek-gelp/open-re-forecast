"""Production health check: is the public forecast fresh and are the APIs answering."""
from .check import check

__all__ = ["check"]
