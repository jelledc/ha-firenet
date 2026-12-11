"""Client for RIKA's Firenet cloud. No Home Assistant imports allowed here."""

from .client import BASE_URL, FirenetClient, Stove
from .errors import FirenetAuthError, FirenetConnectionError, FirenetError
from .status import StoveState, StoveStatus, parse_temperature

__all__ = [
    "BASE_URL",
    "FirenetAuthError",
    "FirenetClient",
    "FirenetConnectionError",
    "FirenetError",
    "Stove",
    "StoveState",
    "StoveStatus",
    "parse_temperature",
]
