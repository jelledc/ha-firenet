"""Firenet ends sessions early: the integration logs in again instead of going stale."""

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers.event import async_track_state_change_event
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)

from .conftest import (
    SUMMARY_URL,
    fixture_text,
    login_accepted,
    login_calls,
    login_rejected,
    setup_entry,
    status,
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


async def test_session_refused_after_logging_in_again_fails_the_update(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    firenet,
) -> None:
    entry = await setup_entry(hass)

    aioclient_mock.clear_requests()
    login_accepted(aioclient_mock)
    status_session_expired(aioclient_mock, recovers=False)
    await _next_poll(hass, freezer)

    assert login_calls(aioclient_mock) == 1
    assert hass.states.get(ROOM_TEMPERATURE).state == STATE_UNAVAILABLE
    assert not any(entry.async_get_active_flows(hass, {SOURCE_REAUTH}))


async def test_summary_redirect_to_login_page_logs_in_again(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """HTML pages say "session gone" with a 302 to /web/ rather than a 401."""
    login_accepted(aioclient_mock)
    status(aioclient_mock)

    async def respond(method, url, data):
        if login_calls(aioclient_mock) < 2:
            return AiohttpClientMockResponse(
                method, url, status=302, headers={"Location": "/web/"}
            )
        return AiohttpClientMockResponse(method, url, text=fixture_text("summary.html"))

    aioclient_mock.get(SUMMARY_URL, side_effect=respond)

    entry = await setup_entry(hass)

    assert entry.state is ConfigEntryState.LOADED
    assert login_calls(aioclient_mock) == 2


async def test_polls_never_log_in_while_the_session_works(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    firenet,
) -> None:
    """Re-login is driven by Firenet's answers, not by the cookie's expiry date."""
    await setup_entry(hass)
    assert login_calls(aioclient_mock) == 1

    freezer.tick(timedelta(days=15))  # past the cookie's 14-day Expires
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    await _next_poll(hass, freezer)

    assert login_calls(aioclient_mock) == 1
    assert hass.states.get(ROOM_TEMPERATURE).state == "18.1"


async def test_rejected_password_during_polling_starts_reauth(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    firenet,
) -> None:
    entry = await setup_entry(hass)

    aioclient_mock.clear_requests()
    login_rejected(aioclient_mock)
    status_session_expired(aioclient_mock)
    await _next_poll(hass, freezer)

    assert any(entry.async_get_active_flows(hass, {SOURCE_REAUTH}))
