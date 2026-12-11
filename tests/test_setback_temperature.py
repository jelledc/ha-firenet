"""Setback temperature: the room temperature Comfort keeps outside heating times."""

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.number import ATTR_VALUE, SERVICE_SET_VALUE
from homeassistant.components.number import DOMAIN as NUMBER_DOMAIN
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import translation
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
)

from custom_components.firenet.const import DOMAIN

from .conftest import (
    STOVE_ID,
    controls_accepted,
    next_poll,
    posted_controls,
    setup_entry,
    status,
    status_json,
)

SETBACK_TEMPERATURE = "number.living_room_stove_setback_temperature"


async def set_setback_temperature(hass: HomeAssistant, value: float) -> None:
    await hass.services.async_call(
        NUMBER_DOMAIN,
        SERVICE_SET_VALUE,
        {ATTR_ENTITY_ID: SETBACK_TEMPERATURE, ATTR_VALUE: value},
        blocking=True,
    )


async def test_setback_temperature_shows_the_stoves_setting(
    hass: HomeAssistant, firenet
) -> None:
    await setup_entry(hass)

    state = hass.states.get(SETBACK_TEMPERATURE)
    # The owner's stove's setBackTemperature, "17".
    assert float(state.state) == 17
    assert state.attributes["min"] == 12
    assert state.attributes["max"] == 20
    assert state.attributes["step"] == 1
    assert state.attributes["unit_of_measurement"] == "°C"


@pytest.mark.parametrize(("reported", "shown"), [("19", 19), ("1024", None)])
async def test_setback_temperature_changed_in_the_app_shows_on_the_next_poll(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    freezer: FrozenDateTimeFactory,
    firenet,
    reported: str,
    shown: float | None,
) -> None:
    await setup_entry(hass)
    aioclient_mock.clear_requests()
    status(aioclient_mock, status_json(controls={"setBackTemperature": reported}))

    await next_poll(hass, freezer)

    state = hass.states.get(SETBACK_TEMPERATURE).state
    if shown is None:
        assert state == STATE_UNKNOWN
    else:
        assert float(state) == shown


async def test_setback_temperature_has_a_stable_unique_id(
    hass: HomeAssistant, entity_registry: er.EntityRegistry, firenet
) -> None:
    await setup_entry(hass)

    entry = entity_registry.async_get(SETBACK_TEMPERATURE)
    assert entry.unique_id == f"{STOVE_ID}_setback_temperature"
    assert entry.translation_key == "setback_temperature"


@pytest.mark.parametrize(
    ("language", "name"),
    [("en", "Setback temperature"), ("nl", "Verlaagde temperatuur")],
)
async def test_setback_temperature_is_named_in_english_and_dutch(
    hass: HomeAssistant, firenet, language: str, name: str
) -> None:
    await setup_entry(hass)

    translations = await translation.async_get_translations(
        hass, language, "entity", {DOMAIN}
    )

    key = f"component.{DOMAIN}.entity.number.setback_temperature.name"
    assert translations[key] == name


async def test_setting_setback_temperature_posts_fresh_controls_with_only_it_changed(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, firenet
) -> None:
    await setup_entry(hass)
    # Someone changed the stove in the Firenet app since the last poll.
    fresh = status_json(controls={"revision": 1700999999, "onOff": False})
    aioclient_mock.clear_requests()
    status(aioclient_mock, fresh)
    controls_accepted(aioclient_mock)

    await set_setback_temperature(hass, 15)

    # Firenet sends temperatures as whole-degree strings and expects them back so.
    assert posted_controls(aioclient_mock) == [
        {**fresh["controls"], "setBackTemperature": "15"}
    ]


async def test_new_setback_temperature_shows_without_waiting_for_a_poll(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, firenet
) -> None:
    await setup_entry(hass)
    aioclient_mock.clear_requests()
    status(aioclient_mock, status_json(controls={"setBackTemperature": "15"}))
    controls_accepted(aioclient_mock)

    await set_setback_temperature(hass, 15)

    assert float(hass.states.get(SETBACK_TEMPERATURE).state) == 15


@pytest.mark.parametrize("value", [11, 21])
async def test_setback_temperature_outside_12_to_20_is_refused_without_writing(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, firenet, value: int
) -> None:
    await setup_entry(hass)
    controls_accepted(aioclient_mock)

    with pytest.raises(ServiceValidationError):
        await set_setback_temperature(hass, value)

    assert posted_controls(aioclient_mock) == []
