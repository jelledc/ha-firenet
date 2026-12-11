"""Heating power: the % Manual and Automatic burn at."""

from datetime import timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import translation
from pytest_homeassistant_custom_component.common import async_fire_time_changed
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.firenet.const import DOMAIN

from .conftest import STOVE_ID, setup_entry, status, status_json

HEATING_POWER = "number.living_room_stove_heating_power"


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
