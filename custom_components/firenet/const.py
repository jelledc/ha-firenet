"""Constants for the Firenet integration."""

from datetime import timedelta

DOMAIN = "firenet"
MANUFACTURER = "RIKA"

# How often the stove's status is read. Fixed on purpose, not a user option.
SCAN_INTERVAL = timedelta(seconds=30)
