"""The stove's status, pellet consumption, runtime and error code sensors."""

import pytest
from homeassistant.const import STATE_UNKNOWN, UnitOfMass, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import translation
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.firenet.const import DOMAIN

from .conftest import (
    STOVE_ID,
    login_accepted,
    setup_entry,
    status,
    status_json,
    summary,
)

STOVE_STATUS = "sensor.living_room_stove_status"
PELLET_CONSUMPTION = "sensor.living_room_stove_pellet_consumption"
RUNTIME = "sensor.living_room_stove_runtime"
ERROR_CODE = "sensor.living_room_stove_error_code"


def _firenet_with_status(aioclient_mock: AiohttpClientMocker, body: dict) -> None:
    login_accepted(aioclient_mock)
    summary(aioclient_mock)
    status(aioclient_mock, body)


async def test_status_shows_what_the_stove_is_doing(
    hass: HomeAssistant, firenet
) -> None:
    await setup_entry(hass)

    # The recording has statusMainState 3, statusSubState 1.
    state = hass.states.get(STOVE_STATUS)
    assert state is not None
    assert state.state == "starting_up"
    assert state.attributes["device_class"] == "enum"


# RIKA's web-page algorithm, as quoted in docs/research/rika-firenet-cloud-api.md.
@pytest.mark.parametrize(
    ("main", "sub", "shown"),
    [
        (1, 0, "off"),
        (1, 1, "standby"),
        (1, 2, "external_request"),
        (1, 3, "standby"),
        (2, 0, "ignition"),
        (3, 1, "starting_up"),
        (4, 0, "running"),
        (5, 0, "clean"),
        (5, 3, "big_clean"),
        (5, 4, "big_clean"),
        (6, 0, "burn_off"),
        (11, 0, "split_log_check"),
        (13, 0, "split_log_check"),
        (14, 0, "split_log_check"),
        (16, 0, "split_log_check"),
        (17, 0, "split_log_check"),
        (50, 0, "split_log_check"),
        (20, 0, "split_log_mode"),
        (21, 0, "split_log_mode"),
        ("5", "3", "big_clean"),  # numbers sent as strings
    ],
)
async def test_status_follows_rikas_algorithm(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, main, sub, shown
) -> None:
    _firenet_with_status(
        aioclient_mock,
        status_json(sensors={"statusMainState": main, "statusSubState": sub}),
    )

    await setup_entry(hass)

    assert hass.states.get(STOVE_STATUS).state == shown


async def test_pellet_consumption_is_the_lifetime_total(
    hass: HomeAssistant, firenet
) -> None:
    await setup_entry(hass)

    # The recording has parameterFeedRateTotal 4500.
    state = hass.states.get(PELLET_CONSUMPTION)
    assert state is not None
    assert state.state == "4500"
    assert state.attributes["unit_of_measurement"] == UnitOfMass.KILOGRAMS
    assert state.attributes["device_class"] == "weight"
    assert state.attributes["state_class"] == "total_increasing"


async def test_runtime_is_the_pellet_runtime_counter(
    hass: HomeAssistant, firenet
) -> None:
    await setup_entry(hass)

    # The recording has parameterRuntimePellets 5024.
    state = hass.states.get(RUNTIME)
    assert state is not None
    assert state.state == "5024"
    assert state.attributes["unit_of_measurement"] == UnitOfTime.HOURS
    assert state.attributes["device_class"] == "duration"
    assert state.attributes["state_class"] == "total_increasing"


@pytest.mark.parametrize(
    ("reported", "shown"),
    [
        (0, "0"),  # the recording: no error
        (8, "8"),  # ignition failed (with statusSubError 16)
        (32768, "32768"),  # smoke fan
    ],
)
async def test_error_code_reports_the_status_error(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, reported, shown
) -> None:
    _firenet_with_status(aioclient_mock, status_json(sensors={"statusError": reported}))

    await setup_entry(hass)

    assert hass.states.get(ERROR_CODE).state == shown


async def test_frost_protection_comes_before_the_main_state(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    _firenet_with_status(
        aioclient_mock,
        status_json(
            sensors={
                "statusFrostStarted": True,
                "statusMainState": 4,
                "statusSubState": 0,
            }
        ),
    )

    await setup_entry(hass)

    assert hass.states.get(STOVE_STATUS).state == "frost_protection"


@pytest.mark.parametrize(
    ("operating_mode", "bake_target", "oven", "shown"),
    [
        (3, "220", "215", "baking"),  # within 10 °C of the bake target
        (3, "220", "225", "baking"),  # above the target counts too
        (3, "220", "210", "heating_up"),
        (3, "220", "150", "heating_up"),
        (3, "1024", "150", "running"),  # no bake target: not bake mode
        (3, "220", "1024", "running"),  # no oven sensor: not bake mode
        (2, "220", "150", "running"),  # comfort, not bake mode
    ],
)
async def test_running_in_bake_mode_shows_baking_or_heating_up(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    operating_mode,
    bake_target,
    oven,
    shown,
) -> None:
    _firenet_with_status(
        aioclient_mock,
        status_json(
            controls={"operatingMode": operating_mode, "bakeTemperature": bake_target},
            sensors={
                "statusMainState": 4,
                "statusSubState": 0,
                "inputBakeTemperature": oven,
            },
        ),
    )

    await setup_entry(hass)

    assert hass.states.get(STOVE_STATUS).state == shown


@pytest.mark.parametrize(
    "sensors",
    [
        {"statusMainState": 1, "statusSubState": 7},  # RIKA: "Substate Unknown"
        {"statusMainState": 0, "statusSubState": 0},
        {"statusMainState": 99, "statusSubState": 0},
        {"statusMainState": None, "statusSubState": None},
    ],
)
async def test_unknown_state_combination_is_unknown(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, sensors
) -> None:
    _firenet_with_status(aioclient_mock, status_json(sensors=sensors))

    await setup_entry(hass)

    assert hass.states.get(STOVE_STATUS).state == STATE_UNKNOWN
    # The other sensors are unaffected.
    assert hass.states.get(PELLET_CONSUMPTION).state == "4500"


@pytest.mark.parametrize("language", ["en", "nl"])
async def test_every_status_has_a_translated_name(
    hass: HomeAssistant, firenet, language
) -> None:
    await setup_entry(hass)
    options = hass.states.get(STOVE_STATUS).attributes["options"]

    translations = await translation.async_get_translations(
        hass, language, "entity", {DOMAIN}
    )

    prefix = f"component.{DOMAIN}.entity.sensor.status.state"
    missing = [o for o in options if f"{prefix}.{o}" not in translations]
    assert len(options) == 14
    assert missing == []


@pytest.mark.parametrize(
    ("entity_id", "key"),
    [
        (STOVE_STATUS, "status"),
        (PELLET_CONSUMPTION, "pellet_consumption"),
        (RUNTIME, "runtime"),
        (ERROR_CODE, "error_code"),
    ],
)
async def test_sensors_have_stable_unique_ids(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    firenet,
    entity_id,
    key,
) -> None:
    await setup_entry(hass)

    entry = entity_registry.async_get(entity_id)
    assert entry is not None
    assert entry.unique_id == f"{STOVE_ID}_{key}"
    assert entry.translation_key == key
