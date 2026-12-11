"""Polls the stove's status for every Firenet entity."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    ControlChanges,
    FirenetAuthError,
    FirenetClient,
    FirenetError,
    FirenetNotInComfortError,
    Stove,
    StoveStatus,
)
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
        # One write at a time: the revision lock has one-second resolution.
        self._write_lock = asyncio.Lock()

    async def _async_update_data(self) -> StoveStatus:
        try:
            return await self.client.get_status(self.stove.id)
        except FirenetAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except FirenetError as err:
            raise UpdateFailed(f"Could not read the stove's status: {err}") from err

    async def async_write(self, changes: ControlChanges) -> None:
        """Change the given controls, then show the stove's new state right away.

        Raises HomeAssistantError if Firenet doesn't accept the change, and
        starts reauth if it rejects the password.
        """
        async with self._write_lock:
            try:
                await self.client.set_controls(self.stove.id, changes)
            except FirenetNotInComfortError as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="target_temperature_needs_comfort",
                ) from err
            except FirenetError as err:
                if isinstance(err, FirenetAuthError):
                    # As for a poll: the stored password no longer works.
                    self.config_entry.async_start_reauth(self.hass)
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="write_failed",
                    translation_placeholders={"error": str(err)},
                ) from err
            await self.async_refresh()
