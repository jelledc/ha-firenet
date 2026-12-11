"""The Firenet integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .api import FirenetClient
from .const import DOMAIN, MANUFACTURER

type FirenetConfigEntry = ConfigEntry[FirenetClient]


async def async_setup_entry(hass: HomeAssistant, entry: FirenetConfigEntry) -> bool:
    """Log in, find the account's stove and register it as a device."""
    # Firenet authenticates with a cookie, so the client gets its own session
    # rather than Home Assistant's shared one.
    client = FirenetClient(
        async_create_clientsession(hass),
        entry.data[CONF_EMAIL],
        entry.data[CONF_PASSWORD],
    )
    await client.login()
    stoves = await client.list_stoves()

    device_registry = dr.async_get(hass)
    for stove in stoves:
        device_registry.async_get_or_create(
            config_entry_id=entry.entry_id,
            identifiers={(DOMAIN, stove.id)},
            manufacturer=MANUFACTURER,
            name=stove.name,
        )

    entry.runtime_data = client
    return True


async def async_unload_entry(hass: HomeAssistant, entry: FirenetConfigEntry) -> bool:
    """Unload a config entry."""
    return True
