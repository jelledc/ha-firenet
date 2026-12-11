"""The Firenet integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryError,
    ConfigEntryNotReady,
)
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .api import FirenetAuthError, FirenetClient, FirenetConnectionError
from .const import DOMAIN
from .coordinator import FirenetCoordinator

PLATFORMS = [Platform.CLIMATE, Platform.NUMBER, Platform.SENSOR]

type FirenetConfigEntry = ConfigEntry[FirenetCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: FirenetConfigEntry) -> bool:
    """Log in, find the account's stove, and start polling its status."""
    # Firenet authenticates with a cookie, so the client gets its own session
    # rather than Home Assistant's shared one.
    client = FirenetClient(
        async_create_clientsession(hass),
        entry.data[CONF_EMAIL],
        entry.data[CONF_PASSWORD],
    )
    try:
        await client.login()
        stoves = await client.list_stoves()
    except FirenetAuthError as err:
        raise ConfigEntryAuthFailed(str(err)) from err
    except FirenetConnectionError as err:
        raise ConfigEntryNotReady(str(err)) from err

    if not stoves:
        raise ConfigEntryError(translation_domain=DOMAIN, translation_key="no_stoves")

    # v1 supports a single stove: the account's first. Its entities create the
    # device; other stoves on the account are left alone.
    coordinator = FirenetCoordinator(hass, entry, client, stoves[0])
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: FirenetConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
