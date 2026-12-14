"""The stove's thermostat, and the write path every control goes through."""

import asyncio
import logging

import aiohttp
import pytest
from homeassistant.components.climate import (
    ATTR_HVAC_MODE,
    ATTR_PRESET_MODE,
    SERVICE_SET_HVAC_MODE,
    SERVICE_SET_PRESET_MODE,
    SERVICE_SET_TEMPERATURE,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.components.climate import DOMAIN as CLIMATE_DOMAIN
from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.const import (
    ATTR_ENTITY_ID,
    ATTR_TEMPERATURE,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceNotSupported
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import icon, translation
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMocker,
    AiohttpClientMockResponse,
)

from custom_components.firenet.const import DOMAIN

from .conftest import (
    CONTROLS_URL,
    LOGIN_URL,
    STATUS_URL,
    STOVE_ID,
    controls_accepted,
    login_accepted,
    login_rejected,
    posted_controls,
    responses,
    setup_entry,
    status,
    status_json,
    status_session_expired,
    status_unreachable,
    summary,
)

CLIMATE = "climate.living_room_stove"
FRESH_REVISION = 1700999999


async def set_hvac_mode(hass: HomeAssistant, mode: HVACMode) -> None:
    await hass.services.async_call(
        CLIMATE_DOMAIN,
        SERVICE_SET_HVAC_MODE,
        {ATTR_ENTITY_ID: CLIMATE, ATTR_HVAC_MODE: mode},
        blocking=True,
    )


async def test_thermostat_shows_heat_and_the_room_temperature(
    hass: HomeAssistant, firenet
) -> None:
    await setup_entry(hass)

    state = hass.states.get(CLIMATE)
    assert state.state == HVACMode.HEAT
    assert state.attributes["hvac_modes"] == [HVACMode.OFF, HVACMode.HEAT]
    assert state.attributes["current_temperature"] == 21.4


async def test_thermostat_is_off_when_the_stove_is_off(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    login_accepted(aioclient_mock)
    summary(aioclient_mock)
    status(aioclient_mock, status_json(controls={"onOff": False}))

    await setup_entry(hass)

    assert hass.states.get(CLIMATE).state == HVACMode.OFF


async def test_thermostat_has_a_stable_unique_id(
    hass: HomeAssistant, entity_registry: er.EntityRegistry, firenet
) -> None:
    await setup_entry(hass)

    assert entity_registry.async_get(CLIMATE).unique_id == f"{STOVE_ID}_climate"


async def test_turning_off_posts_fresh_controls_with_only_on_off_changed(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, firenet
) -> None:
    await setup_entry(hass)
    # Someone changed the stove in the Firenet app since the last poll.
    fresh = status_json(controls={"revision": FRESH_REVISION, "heatingPower": 70})
    aioclient_mock.clear_requests()
    status(aioclient_mock, fresh)
    controls_accepted(aioclient_mock)

    await set_hvac_mode(hass, HVACMode.OFF)

    assert posted_controls(aioclient_mock) == [{**fresh["controls"], "onOff": False}]


async def test_heat_turns_the_stove_on_and_shows_it_without_waiting_for_a_poll(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    login_accepted(aioclient_mock)
    summary(aioclient_mock)
    status(aioclient_mock, status_json(controls={"onOff": False}))
    await setup_entry(hass)
    assert hass.states.get(CLIMATE).state == HVACMode.OFF
    aioclient_mock.clear_requests()
    status(aioclient_mock, status_json(controls={"onOff": True}))
    controls_accepted(aioclient_mock)

    await set_hvac_mode(hass, HVACMode.HEAT)

    assert [c["onOff"] for c in posted_controls(aioclient_mock)] == [True]
    assert hass.states.get(CLIMATE).state == HVACMode.HEAT


async def test_outdated_revision_is_retried_once_on_fresh_controls(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, firenet
) -> None:
    await setup_entry(hass)
    first = status_json(controls={"revision": 1700000001})
    # The Firenet app wrote in between: new revision and a new heating power.
    second = status_json(controls={"revision": 1700000002, "heatingPower": 80})
    aioclient_mock.clear_requests()
    aioclient_mock.get(
        STATUS_URL,
        side_effect=responses({"json": first}, {"json": second}, {"json": second}),
    )
    aioclient_mock.post(
        CONTROLS_URL,
        side_effect=responses(
            {"status": 404, "text": "Revision 1700000001 is outdated!"},
            {"text": "OK"},
        ),
    )

    await set_hvac_mode(hass, HVACMode.OFF)

    assert posted_controls(aioclient_mock) == [
        {**first["controls"], "onOff": False},
        {**second["controls"], "onOff": False},
    ]


@pytest.mark.parametrize(
    ("refusal", "attempts"),
    [
        ({"status": 404, "text": "Revision 1700195687 is outdated!"}, 2),
        ({"status": 404, "text": "Stove 12345678 is not registered for user x"}, 1),
        ({"status": 200, "text": "Something else"}, 1),
        ({"exc": aiohttp.ClientConnectionError()}, 1),
    ],
)
async def test_a_write_that_fails_raises_an_error_and_keeps_the_state(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, firenet, refusal, attempts
) -> None:
    await setup_entry(hass)
    aioclient_mock.clear_requests()
    status(aioclient_mock)
    aioclient_mock.post(CONTROLS_URL, **refusal)

    with pytest.raises(HomeAssistantError) as raised:
        await set_hvac_mode(hass, HVACMode.OFF)

    assert raised.value.translation_key == "write_failed"
    assert len(posted_controls(aioclient_mock)) == attempts
    assert hass.states.get(CLIMATE).state == HVACMode.HEAT


async def test_a_write_fails_when_the_fresh_status_cannot_be_read(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, firenet
) -> None:
    await setup_entry(hass)
    aioclient_mock.clear_requests()
    status_unreachable(aioclient_mock)
    controls_accepted(aioclient_mock)

    with pytest.raises(HomeAssistantError):
        await set_hvac_mode(hass, HVACMode.OFF)

    assert posted_controls(aioclient_mock) == []


async def test_writes_are_sent_one_at_a_time(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, firenet
) -> None:
    await setup_entry(hass)
    aioclient_mock.clear_requests()
    status(aioclient_mock)
    first_post_started = asyncio.Event()
    release_first_post = asyncio.Event()

    async def slow_first_post(method, url, data):
        if not first_post_started.is_set():
            first_post_started.set()
            await release_first_post.wait()
        return AiohttpClientMockResponse(method, url, text="OK")

    aioclient_mock.post(CONTROLS_URL, side_effect=slow_first_post)

    turn_off = hass.async_create_task(set_hvac_mode(hass, HVACMode.OFF))
    await first_post_started.wait()
    turn_on = hass.async_create_task(set_hvac_mode(hass, HVACMode.HEAT))
    for _ in range(20):
        await asyncio.sleep(0)
    # The second write hasn't even read the status while the first is in flight.
    assert [method for method, *_ in aioclient_mock.mock_calls] == ["GET", "POST"]

    release_first_post.set()
    await turn_off
    await turn_on

    assert [c["onOff"] for c in posted_controls(aioclient_mock)] == [False, True]


@pytest.mark.parametrize(
    ("service", "on_off"), [(SERVICE_TURN_OFF, False), (SERVICE_TURN_ON, True)]
)
async def test_turn_on_and_off_switch_the_stove(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, firenet, service, on_off
) -> None:
    await setup_entry(hass)
    aioclient_mock.clear_requests()
    status(aioclient_mock)
    controls_accepted(aioclient_mock)

    await hass.services.async_call(
        CLIMATE_DOMAIN, service, {ATTR_ENTITY_ID: CLIMATE}, blocking=True
    )

    assert [c["onOff"] for c in posted_controls(aioclient_mock)] == [on_off]


async def test_a_write_on_an_expired_session_logs_in_again_and_lands(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, firenet
) -> None:
    await setup_entry(hass)
    aioclient_mock.clear_requests()
    login_accepted(aioclient_mock)
    status(aioclient_mock)
    aioclient_mock.post(
        CONTROLS_URL,
        side_effect=responses(
            {"status": 401, "text": "Authorisation required!"}, {"text": "OK"}
        ),
    )

    await set_hvac_mode(hass, HVACMode.OFF)

    assert [c["onOff"] for c in posted_controls(aioclient_mock)] == [False, False]
    assert [str(url) for method, url, *_ in aioclient_mock.mock_calls].count(
        LOGIN_URL
    ) == 1


async def test_a_write_whose_password_is_rejected_starts_reauth(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, firenet
) -> None:
    entry = await setup_entry(hass)
    aioclient_mock.clear_requests()
    login_rejected(aioclient_mock)
    status_session_expired(aioclient_mock)
    controls_accepted(aioclient_mock)

    with pytest.raises(HomeAssistantError) as raised:
        await set_hvac_mode(hass, HVACMode.OFF)

    assert raised.value.translation_key == "write_failed"
    assert posted_controls(aioclient_mock) == []
    assert any(entry.async_get_active_flows(hass, {SOURCE_REAUTH}))


@pytest.mark.parametrize(
    ("operating_mode", "preset"),
    [(0, "manual"), (1, "automatic"), (2, "comfort"), ("2", "comfort")],
)
async def test_preset_shows_the_stoves_operating_mode(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, operating_mode, preset
) -> None:
    login_accepted(aioclient_mock)
    summary(aioclient_mock)
    status(aioclient_mock, status_json(controls={"operatingMode": operating_mode}))

    await setup_entry(hass)

    state = hass.states.get(CLIMATE)
    assert state.attributes["preset_modes"] == ["manual", "automatic", "comfort"]
    assert state.attributes["preset_mode"] == preset


@pytest.mark.parametrize("operating_mode", [3, 7, None, "bake"])
async def test_an_operating_mode_outside_firenets_three_shows_no_preset(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, operating_mode
) -> None:
    login_accepted(aioclient_mock)
    summary(aioclient_mock)
    status(aioclient_mock, status_json(controls={"operatingMode": operating_mode}))

    await setup_entry(hass)

    state = hass.states.get(CLIMATE)
    assert state.state == HVACMode.HEAT
    assert state.attributes["preset_mode"] is None


@pytest.mark.parametrize(
    ("preset", "operating_mode"), [("manual", 0), ("automatic", 1), ("comfort", 2)]
)
async def test_picking_a_preset_sets_the_operating_mode(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, preset, operating_mode
) -> None:
    login_accepted(aioclient_mock)
    summary(aioclient_mock)
    status(aioclient_mock, status_json(controls={"operatingMode": 3}))
    await setup_entry(hass)
    fresh = status_json(controls={"revision": FRESH_REVISION, "operatingMode": 3})
    aioclient_mock.clear_requests()
    status(aioclient_mock, fresh)
    controls_accepted(aioclient_mock)

    await hass.services.async_call(
        CLIMATE_DOMAIN,
        SERVICE_SET_PRESET_MODE,
        {ATTR_ENTITY_ID: CLIMATE, ATTR_PRESET_MODE: preset},
        blocking=True,
    )

    assert posted_controls(aioclient_mock) == [
        {**fresh["controls"], "operatingMode": operating_mode}
    ]


@pytest.mark.parametrize(
    ("language", "labels"),
    [
        ("en", {"manual": "Manual", "automatic": "Automatic", "comfort": "Comfort"}),
        (
            "nl",
            {"manual": "Handmatig", "automatic": "Automatisch", "comfort": "Comfort"},
        ),
    ],
)
async def test_presets_carry_firenets_labels(
    hass: HomeAssistant, firenet, language, labels
) -> None:
    await setup_entry(hass)

    translations = await translation.async_get_translations(
        hass, language, "entity", {DOMAIN}
    )

    prefix = f"component.{DOMAIN}.entity.climate.climate.state_attributes.preset_mode"
    assert {
        preset: translations.get(f"{prefix}.state.{preset}")
        for preset in hass.states.get(CLIMATE).attributes["preset_modes"]
    } == labels


async def test_presets_carry_their_icons(hass: HomeAssistant, firenet) -> None:
    await setup_entry(hass)

    icons = await icon.async_get_icons(hass, "entity", {DOMAIN})

    preset_icons = icons[DOMAIN]["climate"]["climate"]["state_attributes"][
        "preset_mode"
    ]["state"]
    assert {
        preset: preset_icons.get(preset)
        for preset in hass.states.get(CLIMATE).attributes["preset_modes"]
    } == {
        "manual": "mdi:hand-back-right",
        "automatic": "mdi:calendar-clock",
        "comfort": "mdi:sofa",
    }


async def setup_in_mode(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, operating_mode: int
) -> None:
    login_accepted(aioclient_mock)
    summary(aioclient_mock)
    status(
        aioclient_mock,
        status_json(
            controls={"operatingMode": operating_mode, "targetTemperature": "21"}
        ),
    )
    await setup_entry(hass)


async def test_comfort_offers_the_target_temperature(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    await setup_in_mode(hass, aioclient_mock, 2)

    state = hass.states.get(CLIMATE)
    assert state.attributes["supported_features"] & (
        ClimateEntityFeature.TARGET_TEMPERATURE
    )
    assert state.attributes["temperature"] == 21.0
    assert state.attributes["min_temp"] == 14
    assert state.attributes["max_temp"] == 28
    assert state.attributes["target_temp_step"] == 1


@pytest.mark.parametrize("operating_mode", [0, 1, 3])
async def test_other_modes_offer_no_target_temperature(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, operating_mode
) -> None:
    await setup_in_mode(hass, aioclient_mock, operating_mode)

    state = hass.states.get(CLIMATE)
    assert not state.attributes["supported_features"] & (
        ClimateEntityFeature.TARGET_TEMPERATURE
    )
    assert "temperature" not in state.attributes


async def set_temperature(hass: HomeAssistant, temperature: float) -> None:
    await hass.services.async_call(
        CLIMATE_DOMAIN,
        SERVICE_SET_TEMPERATURE,
        {ATTR_ENTITY_ID: CLIMATE, ATTR_TEMPERATURE: temperature},
        blocking=True,
    )


@pytest.mark.parametrize(
    ("temperature", "sent"),
    [
        (22, "22"),
        (14, "14"),
        (28, "28"),
        (21.4, "21"),
        (21.5, "22"),
        (22.5, "23"),
    ],
)
async def test_setting_the_target_temperature_in_comfort_sends_it(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, temperature, sent
) -> None:
    await setup_in_mode(hass, aioclient_mock, 2)
    fresh = status_json(controls={"revision": FRESH_REVISION, "operatingMode": 2})
    aioclient_mock.clear_requests()
    status(aioclient_mock, fresh)
    controls_accepted(aioclient_mock)

    await set_temperature(hass, temperature)

    assert posted_controls(aioclient_mock) == [
        {**fresh["controls"], "targetTemperature": sent}
    ]


@pytest.mark.parametrize("operating_mode", [0, 1, 3])
async def test_a_target_temperature_outside_comfort_is_refused(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, operating_mode
) -> None:
    await setup_in_mode(hass, aioclient_mock, operating_mode)
    aioclient_mock.clear_requests()
    status(aioclient_mock)
    controls_accepted(aioclient_mock)

    # Home Assistant refuses it: outside Comfort the feature isn't offered.
    with pytest.raises(ServiceNotSupported):
        await set_temperature(hass, 22)

    assert posted_controls(aioclient_mock) == []


@pytest.mark.parametrize("operating_mode", [0, 1, 3])
async def test_a_target_temperature_is_refused_when_the_stove_just_left_comfort(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, operating_mode
) -> None:
    # Comfort at the last poll, but someone changed the mode in the app since.
    await setup_in_mode(hass, aioclient_mock, 2)
    aioclient_mock.clear_requests()
    status(aioclient_mock, status_json(controls={"operatingMode": operating_mode}))
    controls_accepted(aioclient_mock)

    with pytest.raises(HomeAssistantError) as raised:
        await set_temperature(hass, 22)

    assert raised.value.translation_key == "target_temperature_needs_comfort"
    assert posted_controls(aioclient_mock) == []


@pytest.mark.parametrize("temperature", [13.5, 28.5])
async def test_a_target_temperature_outside_14_to_28_is_refused(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, temperature
) -> None:
    await setup_in_mode(hass, aioclient_mock, 2)
    aioclient_mock.clear_requests()
    status(aioclient_mock)
    controls_accepted(aioclient_mock)

    with pytest.raises(HomeAssistantError):
        await set_temperature(hass, temperature)

    assert posted_controls(aioclient_mock) == []


async def setup_with_status(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    controls: dict | None = None,
    **sensors,
) -> None:
    login_accepted(aioclient_mock)
    summary(aioclient_mock)
    status(aioclient_mock, status_json(controls=controls, sensors=sensors))
    await setup_entry(hass)


# The owner's stove covers the rest (tests/test_owner_stove.py).
@pytest.mark.parametrize(
    ("main", "sub", "action"),
    [
        (1, 2, HVACAction.IDLE),  # external request
        (5, 3, HVACAction.IDLE),  # big clean: burning off the last pellets
        (5, 4, HVACAction.IDLE),
        (11, 0, HVACAction.HEATING),  # split-log check
        (50, 0, HVACAction.HEATING),  # split-log check too
        (20, 0, HVACAction.HEATING),  # split-log mode
    ],
)
async def test_the_action_is_heating_only_while_the_stove_is_burning(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, main, sub, action
) -> None:
    await setup_with_status(
        hass, aioclient_mock, statusMainState=main, statusSubState=sub
    )

    assert hass.states.get(CLIMATE).attributes["hvac_action"] == action


@pytest.mark.parametrize("oven", ["195", "100"])  # baking, heating up
async def test_bake_mode_is_heating(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, oven
) -> None:
    await setup_with_status(
        hass,
        aioclient_mock,
        {"operatingMode": 3, "bakeTemperature": "200"},
        statusMainState=4,
        inputBakeTemperature=oven,
    )

    assert hass.states.get(CLIMATE).attributes["hvac_action"] == HVACAction.HEATING


@pytest.mark.parametrize(
    ("main", "sub", "action"),
    [
        (2, 2, HVACAction.HEATING),  # ignition
        (4, 3, HVACAction.HEATING),  # running
        (1, 3, HVACAction.IDLE),  # standby
        (6, 1, HVACAction.IDLE),  # burn-off
        (1, 0, HVACAction.OFF),  # the stove's own state says off
    ],
)
async def test_frost_protection_is_judged_from_the_state_beneath_it(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, main, sub, action
) -> None:
    # Switched off, but a frost-protection run is under way.
    await setup_with_status(
        hass,
        aioclient_mock,
        {"onOff": False},
        statusFrostStarted=True,
        statusMainState=main,
        statusSubState=sub,
    )

    state = hass.states.get(CLIMATE)
    assert state.state == HVACMode.OFF
    assert state.attributes["hvac_action"] == action


@pytest.mark.parametrize(("main", "sub"), [(2, 2), (4, 3), (1, 3)])
async def test_the_action_is_off_when_switched_off_whatever_the_state(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker, main, sub
) -> None:
    await setup_with_status(
        hass, aioclient_mock, {"onOff": False}, statusMainState=main, statusSubState=sub
    )

    assert hass.states.get(CLIMATE).attributes["hvac_action"] == HVACAction.OFF


async def test_the_action_is_off_when_the_stove_says_off_while_switched_on(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    await setup_with_status(hass, aioclient_mock, statusMainState=1, statusSubState=0)

    state = hass.states.get(CLIMATE)
    assert state.state == HVACMode.HEAT
    assert state.attributes["hvac_action"] == HVACAction.OFF


async def test_an_unknown_state_is_idle_and_logged_for_capture(
    hass: HomeAssistant,
    aioclient_mock: AiohttpClientMocker,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG, logger="custom_components.firenet")

    await setup_with_status(hass, aioclient_mock, statusMainState=9, statusSubState=7)

    assert hass.states.get(CLIMATE).attributes["hvac_action"] == HVACAction.IDLE
    assert "main/sub state 9/7" in caplog.text
