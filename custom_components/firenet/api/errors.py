"""Errors raised by the Firenet client."""


class FirenetError(Exception):
    """Base class for all Firenet client errors."""


class FirenetAuthError(FirenetError):
    """Firenet rejected the email and password."""


class FirenetConnectionError(FirenetError):
    """Firenet could not be reached, or answered in an unexpected way."""


class FirenetNotInComfortError(FirenetError):
    """The target temperature was to change while the stove isn't in Comfort."""
