"""The owner's own stove (a DOMO II), from captures of its /status response.

Captured 2026-12-11; files are named status_domo_ii_<operating mode>_<stove state>.
Scrubbed: name and stoveID replaced with STOVE_NAME / STOVE_ID.
"""

import pytest
from homeassistant.components.climate import HVACAction, HVACMode
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from .conftest import login_accepted, setup_entry, status, status_json, summary


@pytest.mark.parametrize(
    ("fixture", "hvac_mode", "hvac_action", "preset", "stove_status", "room"),
    [
        # Main/sub state 1/3: on, but waiting (room warm enough, or outside
        # the heating times).
        (
            "status_domo_ii_comfort_standby.json",
            HVACMode.HEAT,
            HVACAction.IDLE,
            "comfort",
            "standby",
            "22.0",
        ),
        (
            "status_domo_ii_automatic_standby.json",
            HVACMode.HEAT,
            HVACAction.IDLE,
            "automatic",
            "standby",
            "21.9",
        ),
        # Main/sub state 1/0: switched off; the mode is kept.
        (
            "status_domo_ii_automatic_off.json",
            HVACMode.OFF,
            HVACAction.OFF,
            "automatic",
            "off",
            "21.8",
        ),
        (
            "status_domo_ii_manual_off.json",
            HVACMode.OFF,
            HVACAction.OFF,
            "manual",
            "off",
            "21.9",
        ),
        # Main/sub state 2/2: igniting, flame still cold (39 °C).
        (
            "status_domo_ii_comfort_ignition.json",
            HVACMode.HEAT,
            HVACAction.HEATING,
            "comfort",
            "ignition",
            "20.5",
        ),
        # Main/sub state 3/1: starting up, flame at 95 °C.
        (
            "status_domo_ii_comfort_starting_up.json",
            HVACMode.HEAT,
            HVACAction.HEATING,
            "comfort",
            "starting_up",
            "20.4",
        ),
        # Main/sub state 4/3: burning.
        (
            "status_domo_ii_comfort_running.json",
            HVACMode.HEAT,
            HVACAction.HEATING,
            "comfort",
            "running",
            "21.4",
        ),
        # Main/sub state 6/1: burning off, the room above target (flame 327 °C).
        (
            "status_domo_ii_comfort_burn_off.json",
            HVACMode.HEAT,
            HVACAction.IDLE,
            "comfort",
            "burn_off",
            "23.0",
        ),
        # Main/sub state 5/1: the periodic clean while burning.
        (
            "status_domo_ii_automatic_clean.json",
            HVACMode.HEAT,
            HVACAction.HEATING,
            "automatic",
            "clean",
            "21.5",
        ),
        (
            "status_domo_ii_manual_clean.json",
            HVACMode.HEAT,
            HVACAction.HEATING,
            "manual",
            "clean",
            "21.5",
        ),
    ],
)
async def test_the_owners_stove(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    fixture,
    hvac_mode,
    hvac_action,
    preset,
    stove_status,
    room,
) -> None:
    login_accepted(aioclient_mock)
    summary(aioclient_mock)
    status(aioclient_mock, status_json(fixture=fixture))

    await setup_entry(hass)

    climate = hass.states.get("climate.living_room_stove")
    assert climate.state == hvac_mode
    assert climate.attributes["hvac_action"] == hvac_action
    assert climate.attributes["preset_mode"] == preset

    def state(entity_id: str) -> str:
        return hass.states.get(entity_id).state

    assert state("sensor.living_room_stove_status") == stove_status
    assert state("sensor.living_room_stove_room_temperature") == room
    assert state("number.living_room_stove_heating_power") == "50"
    assert float(state("number.living_room_stove_setback_temperature")) == 17
    assert state("sensor.living_room_stove_error_code") == "0"


async def test_the_target_temperature_shows_in_comfort(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    login_accepted(aioclient_mock)
    summary(aioclient_mock)
    status(aioclient_mock, status_json(fixture="status_domo_ii_comfort_standby.json"))

    await setup_entry(hass)

    climate = hass.states.get("climate.living_room_stove")
    assert climate.attributes["temperature"] == 22
    assert climate.attributes["current_temperature"] == 22
    assert hass.states.get("sensor.living_room_stove_pellet_consumption").state == "416"
    assert hass.states.get("sensor.living_room_stove_runtime").state == "421"
