"""The room temperature sensor and the 30 s status poll behind it."""

from datetime import timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from .conftest import (
    STATUS_URL,
    STOVE_ID,
    login_accepted,
    setup_entry,
    status,
    status_json,
    status_unreachable,
    summary,
)

ROOM_TEMPERATURE = "sensor.living_room_stove_room_temperature"


def _firenet_with_status(aioclient_mock: AiohttpClientMocker, body: dict) -> None:
    login_accepted(aioclient_mock)
    summary(aioclient_mock)
    status(aioclient_mock, body)


# The coordinator schedules its next poll at int(loop time) + a random fraction
# of a second + 30 s, so a poll lands somewhere between 29 and 31 s after the
# last one. Ticks of 28 s ("not yet") and 31 s ("polled") are always on one side.
async def _next_poll(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    freezer.tick(timedelta(seconds=31))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_room_temperature_shows_the_stoves_reading(
    hass: HomeAssistant, firenet
) -> None:
    await setup_entry(hass)

    state = hass.states.get(ROOM_TEMPERATURE)
    assert state is not None
    assert state.state == "18.1"
    assert state.attributes["unit_of_measurement"] == UnitOfTemperature.CELSIUS
    assert state.attributes["device_class"] == "temperature"
    assert state.attributes["state_class"] == "measurement"


async def test_room_temperature_has_a_stable_unique_id(
    hass: HomeAssistant, entity_registry: er.EntityRegistry, firenet
) -> None:
    await setup_entry(hass)

    entry = entity_registry.async_get(ROOM_TEMPERATURE)
    assert entry is not None
    assert entry.unique_id == f"{STOVE_ID}_room_temperature"
    assert entry.translation_key == "room_temperature"


async def test_no_room_sensor_placeholder_is_unknown(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _firenet_with_status(
        aioclient_mock, status_json(sensors={"inputRoomTemperature": "1024"})
    )

    await setup_entry(hass)

    assert hass.states.get(ROOM_TEMPERATURE).state == STATE_UNKNOWN


@pytest.mark.parametrize(
    ("reported", "shown"),
    [("21.5", "21.5"), (21.5, "21.5"), (19, "19.0"), (1024, STATE_UNKNOWN)],
)
async def test_room_temperature_as_string_or_number(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, reported, shown
) -> None:
    _firenet_with_status(
        aioclient_mock, status_json(sensors={"inputRoomTemperature": reported})
    )

    await setup_entry(hass)

    assert hass.states.get(ROOM_TEMPERATURE).state == shown


async def test_room_temperature_updates_every_30_seconds(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    firenet,
) -> None:
    await setup_entry(hass)

    aioclient_mock.clear_requests()
    status(aioclient_mock, status_json(sensors={"inputRoomTemperature": "20.4"}))
    freezer.tick(timedelta(seconds=28))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(ROOM_TEMPERATURE).state == "18.1"

    freezer.tick(timedelta(seconds=3))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get(ROOM_TEMPERATURE).state == "20.4"


async def test_unreachable_cloud_makes_it_unavailable_until_it_returns(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    firenet,
) -> None:
    await setup_entry(hass)

    aioclient_mock.clear_requests()
    status_unreachable(aioclient_mock)
    await _next_poll(hass, freezer)
    assert hass.states.get(ROOM_TEMPERATURE).state == STATE_UNAVAILABLE

    aioclient_mock.clear_requests()
    status(aioclient_mock, status_json(sensors={"inputRoomTemperature": "19.6"}))
    await _next_poll(hass, freezer)
    assert hass.states.get(ROOM_TEMPERATURE).state == "19.6"


@pytest.mark.parametrize(
    "failure",
    [
        {"status": 500, "text": "Stove 12345678 is not registered for user x"},
        {"status": 200, "text": "<html>not json</html>"},
    ],
)
async def test_unexpected_status_response_makes_it_unavailable(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    firenet,
    failure,
) -> None:
    await setup_entry(hass)

    aioclient_mock.clear_requests()
    aioclient_mock.get(STATUS_URL, **failure)
    await _next_poll(hass, freezer)

    assert hass.states.get(ROOM_TEMPERATURE).state == STATE_UNAVAILABLE
