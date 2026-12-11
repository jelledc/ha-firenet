"""Firenet ends sessions early: the integration logs in again instead of going stale."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers.event import async_track_state_change_event
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from .conftest import (
    login_accepted,
    login_calls,
    setup_entry,
    status_json,
    status_session_expired,
)

ROOM_TEMPERATURE = "sensor.living_room_stove_room_temperature"


async def _next_poll(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    freezer.tick(timedelta(seconds=30))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def test_expired_session_logs_in_once_and_the_poll_succeeds(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    firenet,
) -> None:
    await setup_entry(hass)
    shown: list[str] = []

    def record(event: Event) -> None:
        shown.append(event.data["new_state"].state)

    async_track_state_change_event(hass, ROOM_TEMPERATURE, record)

    aioclient_mock.clear_requests()
    login_accepted(aioclient_mock)
    status_session_expired(
        aioclient_mock, status_json(sensors={"inputRoomTemperature": "20.4"})
    )
    await _next_poll(hass, freezer)

    assert login_calls(aioclient_mock) == 1
    assert shown == ["20.4"]
