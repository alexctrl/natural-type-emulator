"""Natural Type Emulator: type text on a host with human-like timing and mistakes."""

from natural_type.planner import Action, Plan, PlannedError, plan_text
from natural_type.profile import PRESETS, ErrorWeights, TypingProfile, resolve_profile

__version__ = "0.1.0"

__all__ = [
    "PRESETS",
    "Action",
    "ErrorWeights",
    "Plan",
    "PlannedError",
    "TypingProfile",
    "__version__",
    "plan_text",
    "resolve_profile",
]
