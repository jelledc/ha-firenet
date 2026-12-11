"""Polls the stove's status for every Firenet entity."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import FirenetAuthError, FirenetClient, FirenetError, Stove, StoveStatus
from .const import DOMAIN, SCAN_INTERVAL

if TYPE_CHECKING:
    from . import FirenetConfigEntry

_LOGGER = logging.getLogger(__name__)


class FirenetCoordinator(DataUpdateCoordinator[StoveStatus]):
    """One per config entry: reads one stove's status every SCAN_INTERVAL."""

    config_entry: FirenetConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: FirenetConfigEntry,
        client: FirenetClient,
        stove: Stove,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.client = client
        self.stove = stove

    async def _async_update_data(self) -> StoveStatus:
        try:
            return await self.client.get_status(self.stove.id)
        except FirenetAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except FirenetError as err:
            raise UpdateFailed(f"Could not read the stove's status: {err}") from err
