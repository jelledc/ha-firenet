"""Client for RIKA's Firenet cloud. No Home Assistant imports allowed here."""

from .client import BASE_URL, FirenetClient, Stove
from .controls import ControlChanges
from .errors import FirenetAuthError, FirenetConnectionError, FirenetError
from .status import OperatingMode, StoveState, StoveStatus, parse_temperature

__all__ = [
    "BASE_URL",
    "ControlChanges",
    "FirenetAuthError",
    "FirenetClient",
    "FirenetConnectionError",
    "FirenetError",
    "OperatingMode",
    "Stove",
    "StoveState",
    "StoveStatus",
    "parse_temperature",
]
