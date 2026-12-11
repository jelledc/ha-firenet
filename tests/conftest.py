"""Shared fixtures: Home Assistant is real, only Firenet's HTTP endpoints are faked."""

import copy
import json
from datetime import timedelta
from pathlib import Path
from typing import Any

import aiohttp
import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)

from custom_components.firenet.const import DOMAIN

FIXTURES = Path(__file__).parent / "fixtures"

BASE_URL = "https://www.rika-firenet.com"
LOGIN_URL = f"{BASE_URL}/web/login"
SUMMARY_URL = f"{BASE_URL}/web/summary"

EMAIL = "Owner@Example.com"
PASSWORD = "correct horse"
STOVE_ID = "12345678"
STOVE_NAME = "Living room stove"
STATUS_URL = f"{BASE_URL}/api/client/{STOVE_ID}/status"
CONTROLS_URL = f"{BASE_URL}/api/client/{STOVE_ID}/controls"

# A live /status response for a DOMO MultiAir (2023-11), from the fork's info.md:
# https://github.com/antibill51/rika-firenet-custom-component/blob/8addc3e3accae79afc67c8b623634ea4f56a3252/info.md#L25-L173
# Scrubbed: name and stoveID replaced with STOVE_NAME / STOVE_ID.
STATUS_FIXTURE = "status_domo_multiair.json"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components/firenet in every test."""


def fixture_text(name: str) -> str:
    return (FIXTURES / name).read_text()


def login_accepted(aioclient_mock: AiohttpClientMocker) -> None:
    """Firenet accepts the credentials: 302 to the summary page."""
    aioclient_mock.post(LOGIN_URL, status=302, headers={"Location": "/web/summary"})


def login_rejected(aioclient_mock: AiohttpClientMocker) -> None:
    """Firenet rejects the credentials: 302 back to the login page."""
    aioclient_mock.post(LOGIN_URL, status=302, headers={"Location": "/web/login"})


def summary(aioclient_mock: AiohttpClientMocker, fixture: str = "summary.html") -> None:
    aioclient_mock.get(
        SUMMARY_URL,
        text=fixture_text(fixture),
        headers={"Content-Type": "text/html; charset=utf-8"},
    )


def status_json(
    *,
    controls: dict[str, Any] | None = None,
    sensors: dict[str, Any] | None = None,
    fixture: str = STATUS_FIXTURE,
    **top_level: Any,
) -> dict[str, Any]:
    """A recorded /status body, with chosen fields overridden.

    status_json(sensors={"inputRoomTemperature": "1024"}) changes one sensor
    and keeps the rest of the recording.
    """
    body = copy.deepcopy(json.loads(fixture_text(fixture)))
    body["controls"].update(controls or {})
    body["sensors"].update(sensors or {})
    body.update(top_level)
    return body


def status(
    aioclient_mock: AiohttpClientMocker, body: dict[str, Any] | None = None
) -> None:
    """Firenet answers /status with `body` (default: the recorded sample)."""
    aioclient_mock.get(STATUS_URL, json=body if body is not None else status_json())


def status_unreachable(aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.get(STATUS_URL, exc=aiohttp.ClientConnectionError())


@pytest.fixture
def firenet(aioclient_mock: AiohttpClientMocker) -> AiohttpClientMocker:
    """An account with one stove that accepts EMAIL / PASSWORD."""
    login_accepted(aioclient_mock)
    summary(aioclient_mock)
    status(aioclient_mock)
    return aioclient_mock


def config_entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title=STOVE_NAME,
        unique_id=EMAIL.lower(),
        data={CONF_EMAIL: EMAIL, CONF_PASSWORD: PASSWORD},
    )


async def setup_entry(hass: HomeAssistant) -> MockConfigEntry:
    """Add a Firenet entry for EMAIL and set it up."""
    entry = config_entry()
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def next_poll(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Let the next poll happen (it is due 29-31 s after the last one)."""
    freezer.tick(timedelta(seconds=31))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


def status_session_expired(
    aioclient_mock: AiohttpClientMocker,
    body: dict[str, Any] | None = None,
    *,
    recovers: bool = True,
) -> None:
    """Firenet ended the session: /status answers 401 until a login happens.

    With recovers=False it keeps answering 401 even after logging in again.
    """
    logins_seen = len(_logins(aioclient_mock))

    async def respond(method, url, data):
        if recovers and len(_logins(aioclient_mock)) > logins_seen:
            return AiohttpClientMockResponse(
                method, url, json=body if body is not None else status_json()
            )
        return AiohttpClientMockResponse(
            method, url, status=401, text="Authorisation required!"
        )

    aioclient_mock.get(STATUS_URL, side_effect=respond)


def _logins(aioclient_mock: AiohttpClientMocker) -> list:
    return [call for call in aioclient_mock.mock_calls if str(call[1]) == LOGIN_URL]


def login_calls(aioclient_mock: AiohttpClientMocker) -> int:
    """How many times the integration posted the login form."""
    return len(_logins(aioclient_mock))


def controls_accepted(aioclient_mock: AiohttpClientMocker) -> None:
    """Firenet accepts every controls write."""
    aioclient_mock.post(CONTROLS_URL, text="OK")


def posted_controls(aioclient_mock: AiohttpClientMocker) -> list[dict[str, Any]]:
    """The controls bodies POSTed to Firenet, in order."""
    return [
        data
        for method, url, data, _ in aioclient_mock.mock_calls
        if method == "POST" and str(url) == CONTROLS_URL
    ]


def responses(*replies: dict[str, Any]):
    """A side effect that answers successive requests with `replies`, in order."""
    pending = list(replies)

    async def reply(method, url, data):
        return AiohttpClientMockResponse(method, url, **pending.pop(0))

    return reply
