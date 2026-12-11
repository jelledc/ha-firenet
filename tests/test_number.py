"""Heating power: the % Manual and Automatic burn at."""

from datetime import timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.number import ATTR_VALUE, SERVICE_SET_VALUE
from homeassistant.components.number import DOMAIN as NUMBER_DOMAIN
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import translation
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.firenet.const import DOMAIN

from .conftest import (
    STOVE_ID,
    controls_accepted,
    posted_controls,
    setup_entry,
    status,
    status_json,
)

HEATING_POWER = "number.living_room_stove_heating_power"


async def set_heating_power(hass: HomeAssistant, value: float) -> None:
    await hass.services.async_call(
        NUMBER_DOMAIN,
        SERVICE_SET_VALUE,
        {ATTR_ENTITY_ID: HEATING_POWER, ATTR_VALUE: value},
        blocking=True,
    )


async def test_heating_power_shows_the_stoves_setting(
    hass: HomeAssistant, firenet
) -> None:
    await setup_entry(hass)

    state = hass.states.get(HEATING_POWER)
    # The recorded sample's heatingPower.
    assert state.state == "45"
    assert state.attributes["min"] == 30
    assert state.attributes["max"] == 100
    assert state.attributes["step"] == 5
    assert state.attributes["unit_of_measurement"] == "%"


async def test_heating_power_changed_in_the_app_shows_on_the_next_poll(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    firenet,
) -> None:
    await setup_entry(hass)
    aioclient_mock.clear_requests()
    status(aioclient_mock, status_json(controls={"heatingPower": "80"}))

    # Home Assistant schedules the poll 29-31 s out (whole second + jitter).
    freezer.tick(timedelta(seconds=31))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    assert hass.states.get(HEATING_POWER).state == "80"


async def test_heating_power_has_a_stable_unique_id(
    hass: HomeAssistant, entity_registry: er.EntityRegistry, firenet
) -> None:
    await setup_entry(hass)

    entry = entity_registry.async_get(HEATING_POWER)
    assert entry.unique_id == f"{STOVE_ID}_heating_power"
    assert entry.translation_key == "heating_power"


@pytest.mark.parametrize(
    ("language", "name"), [("en", "Heating power"), ("nl", "Verwarmingsvermogen")]
)
async def test_heating_power_is_named_in_english_and_dutch(
    hass: HomeAssistant, firenet, language: str, name: str
) -> None:
    await setup_entry(hass)

    translations = await translation.async_get_translations(
        hass, language, "entity", {DOMAIN}
    )

    assert translations[f"component.{DOMAIN}.entity.number.heating_power.name"] == name


async def test_setting_heating_power_posts_fresh_controls_with_only_it_changed(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, firenet
) -> None:
    await setup_entry(hass)
    # Someone changed the stove in the Firenet app since the last poll.
    fresh = status_json(controls={"revision": 1700999999, "onOff": False})
    aioclient_mock.clear_requests()
    status(aioclient_mock, fresh)
    controls_accepted(aioclient_mock)

    await set_heating_power(hass, 70)

    assert posted_controls(aioclient_mock) == [
        {**fresh["controls"], "heatingPower": 70}
    ]


async def test_new_heating_power_shows_without_waiting_for_a_poll(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, firenet
) -> None:
    await setup_entry(hass)
    aioclient_mock.clear_requests()
    status(aioclient_mock, status_json(controls={"heatingPower": 70}))
    controls_accepted(aioclient_mock)

    await set_heating_power(hass, 70)

    assert hass.states.get(HEATING_POWER).state == "70"


@pytest.mark.parametrize("value", [25, 105])
async def test_heating_power_outside_30_to_100_is_refused_without_writing(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, firenet, value: int
) -> None:
    await setup_entry(hass)
    controls_accepted(aioclient_mock)

    with pytest.raises(ServiceValidationError):
        await set_heating_power(hass, value)

    assert posted_controls(aioclient_mock) == []
