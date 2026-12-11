"""The stove's thermostat, and the write path every control goes through."""

from typing import Any

from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    SERVICE_SET_HVAC_MODE,
    HVACMode,
)
from homeassistant.components.climate import DOMAIN as CLIMATE_DOMAIN
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from .conftest import BASE_URL, STOVE_ID, setup_entry, status, status_json

CLIMATE = "climate.living_room_stove"
CONTROLS_URL = f"{BASE_URL}/api/client/{STOVE_ID}/controls"
FRESH_REVISION = 1700999999


def controls_accepted(aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.post(CONTROLS_URL, text="OK")


def posted_controls(aioclient_mock: AiohttpClientMocker) -> list[dict[str, Any]]:
    """The controls bodies POSTed to Firenet, in order."""
    return [
        data
        for method, url, data, _ in aioclient_mock.mock_calls
        if method == "POST" and str(url) == CONTROLS_URL
    ]


async def test_turning_off_posts_fresh_controls_with_only_on_off_changed(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, firenet
) -> None:
    await setup_entry(hass)
    # Someone changed the stove in the Firenet app since the last poll.
    fresh = status_json(controls={"revision": FRESH_REVISION, "heatingPower": 70})
    aioclient_mock.clear_requests()
    status(aioclient_mock, fresh)
    controls_accepted(aioclient_mock)

    await hass.services.async_call(
        CLIMATE_DOMAIN,
        SERVICE_SET_HVAC_MODE,
        {ATTR_ENTITY_ID: CLIMATE, ATTR_HVAC_MODE: HVACMode.OFF},
        blocking=True,
    )

    assert posted_controls(aioclient_mock) == [{**fresh["controls"], "onOff": False}]
