"""Setting up a Firenet config entry."""

import aiohttp
import pytest
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.firenet.const import DOMAIN

from .conftest import (
    EMAIL,
    LOGIN_URL,
    PASSWORD,
    STOVE_ID,
    STOVE_NAME,
    login_accepted,
    login_rejected,
    setup_entry,
    status,
    summary,
)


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


@pytest.mark.parametrize(
    "outage",
    [
        {"exc": aiohttp.ClientConnectionError()},
        {"exc": TimeoutError()},
        {"status": 503, "text": "Service Unavailable"},
    ],
)
async def test_unreachable_cloud_at_setup_is_retried_later(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, outage
) -> None:
    aioclient_mock.post(LOGIN_URL, **outage)

    entry = await setup_entry(hass)

    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_rejected_password_at_setup_starts_reauth(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    login_rejected(aioclient_mock)

    entry = await setup_entry(hass)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert any(entry.async_get_active_flows(hass, {SOURCE_REAUTH}))


async def test_account_without_a_stove_fails_setup_with_a_clear_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    login_accepted(aioclient_mock)
    summary(aioclient_mock, "summary_no_stove.html")

    entry = await setup_entry(hass)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert entry.error_reason_translation_key == "no_stoves"
    assert not any(entry.async_get_active_flows(hass, {SOURCE_REAUTH}))


async def test_only_the_first_stove_of_the_account_gets_a_device(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    device_registry: dr.DeviceRegistry,
) -> None:
    login_accepted(aioclient_mock)
    summary(aioclient_mock, "summary_two_stoves.html")
    status(aioclient_mock)

    entry = await setup_entry(hass)

    assert entry.state is ConfigEntryState.LOADED
    devices = dr.async_entries_for_config_entry(device_registry, entry.entry_id)
    assert [device.identifiers for device in devices] == [{(DOMAIN, STOVE_ID)}]
