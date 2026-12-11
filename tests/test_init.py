"""Setting up a Firenet config entry."""

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.firenet.const import DOMAIN

from .conftest import EMAIL, PASSWORD, STOVE_ID, STOVE_NAME, setup_entry


async def test_setup_creates_one_device_for_the_stove(
    hass: HomeAssistant, device_registry: dr.DeviceRegistry, firenet
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=STOVE_NAME,
        unique_id=EMAIL.lower(),
        data={CONF_EMAIL: EMAIL, CONF_PASSWORD: PASSWORD},
    )
    entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    devices = dr.async_entries_for_config_entry(device_registry, entry.entry_id)
    assert len(devices) == 1
    assert devices[0].identifiers == {(DOMAIN, STOVE_ID)}
    assert devices[0].name == STOVE_NAME
    assert devices[0].manufacturer == "RIKA"


async def test_unloading_removes_the_entities(hass: HomeAssistant, firenet) -> None:
    entry = await setup_entry(hass)
    assert hass.states.get("sensor.living_room_stove_room_temperature") is not None

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.NOT_LOADED
    state = hass.states.get("sensor.living_room_stove_room_temperature")
    assert state is None or state.state == "unavailable"
