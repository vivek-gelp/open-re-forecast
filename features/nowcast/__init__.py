"""0-6 h solar nowcast. v0: persistence of the satellite clear-sky index, blended into NWP as lead time grows."""
from .model import blend_weight, clear_sky_index, persistence_nowcast, ramp_events

__all__ = ["clear_sky_index", "persistence_nowcast", "blend_weight", "ramp_events"]
