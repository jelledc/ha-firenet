"""The stove's state as read from /status, parsed into clean values."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from enum import IntEnum, StrEnum
from typing import Any

_LOGGER = logging.getLogger(__name__)

# Firenet sends "1024" for a temperature it has no sensor or setting for.
NO_VALUE = 1024


def parse_temperature(value: Any) -> float | None:
    """A temperature that arrives as a string or a number; None for "1024"."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except TypeError, ValueError:
        return None
    return None if number == NO_VALUE else number


def parse_int(value: Any) -> int | None:
    """A whole number that may arrive as a number or a string; None for junk."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except TypeError, ValueError:
        return None


class OperatingMode(IntEnum):
    """How the stove decides how hard to burn (Firenet's `operatingMode`)."""

    MANUAL = 0
    AUTOMATIC = 1
    # The only mode in which the stove regulates to the target temperature.
    COMFORT = 2
    # Oven models only.
    BAKE = 3


def parse_operating_mode(value: Any) -> OperatingMode | None:
    """The operating mode; None for one Firenet doesn't document."""
    number = parse_int(value)
    try:
        return None if number is None else OperatingMode(number)
    except ValueError:
        return None


class StoveState(StrEnum):
    """What the stove is doing, as RIKA's own web page names it."""

    FROST_PROTECTION = "frost_protection"
    OFF = "off"
    STANDBY = "standby"
    EXTERNAL_REQUEST = "external_request"
    IGNITION = "ignition"
    STARTING_UP = "starting_up"
    RUNNING = "running"
    HEATING_UP = "heating_up"
    BAKING = "baking"
    CLEAN = "clean"
    BIG_CLEAN = "big_clean"
    BURN_OFF = "burn_off"
    SPLIT_LOG_CHECK = "split_log_check"
    SPLIT_LOG_MODE = "split_log_mode"

    @property
    def burning(self) -> bool:
        """The stove has a fire it is feeding (see GLOSSARY.md)."""
        return self in _BURNING


_BURNING = {
    StoveState.IGNITION,
    StoveState.STARTING_UP,
    StoveState.RUNNING,
    StoveState.HEATING_UP,
    StoveState.BAKING,
    StoveState.CLEAN,
    StoveState.SPLIT_LOG_CHECK,
    StoveState.SPLIT_LOG_MODE,
}


_IDLE_SUB_STATES = {
    0: StoveState.OFF,
    1: StoveState.STANDBY,
    2: StoveState.EXTERNAL_REQUEST,
    3: StoveState.STANDBY,
}
_MAIN_STATES = {
    2: StoveState.IGNITION,
    3: StoveState.STARTING_UP,
    6: StoveState.BURN_OFF,
    **dict.fromkeys((11, 13, 14, 16, 17, 50), StoveState.SPLIT_LOG_CHECK),
    **dict.fromkeys((20, 21), StoveState.SPLIT_LOG_MODE),
}


# Within this many °C of the bake target the oven is baking, not heating up.
_BAKING_MARGIN = 10


def stove_phase(
    controls: Mapping[str, Any], sensors: Mapping[str, Any]
) -> StoveState | None:
    """RIKA's web-page algorithm over statusMainState / statusSubState.

    Leaves frost protection out: the phase is what happens underneath it.
    None for a combination the algorithm doesn't name.
    """
    main = parse_int(sensors.get("statusMainState"))
    sub = parse_int(sensors.get("statusSubState"))
    if main == 4:
        return _running_state(controls, sensors)
    if main == 1:
        phase = _IDLE_SUB_STATES.get(sub)
    elif main == 5:
        phase = StoveState.BIG_CLEAN if sub in (3, 4) else StoveState.CLEAN
    else:
        phase = _MAIN_STATES.get(main)
    if phase is None:
        _LOGGER.debug("No stove state for main/sub state %s/%s", main, sub)
    return phase


def _running_state(
    controls: Mapping[str, Any], sensors: Mapping[str, Any]
) -> StoveState:
    bake_target = parse_temperature(controls.get("bakeTemperature"))
    oven = parse_temperature(sensors.get("inputBakeTemperature"))
    if (
        parse_operating_mode(controls.get("operatingMode")) != OperatingMode.BAKE
        or bake_target is None
        or oven is None
    ):
        return StoveState.RUNNING
    if abs(oven - bake_target) < _BAKING_MARGIN:
        return StoveState.BAKING
    return StoveState.HEATING_UP


@dataclass(frozen=True)
class StoveStatus:
    """One read of a stove's /status.

    Parsed fields are what entities use. `controls` and `sensors` keep the raw
    objects: writes must send the whole `controls` back, and new fields can be
    parsed from them without changing the client.
    """

    room_temperature: float | None
    on: bool
    operating_mode: OperatingMode | None
    target_temperature: float | None
    # The stove state, even during frost protection, which hides it from `state`.
    phase: StoveState | None
    frost_protection_running: bool
    pellet_consumption: int | None
    runtime: int | None
    error_code: int | None
    heating_power: int | None
    setback_temperature: float | None
    controls: Mapping[str, Any]
    sensors: Mapping[str, Any]

    @classmethod
    def from_json(cls, body: Mapping[str, Any]) -> StoveStatus:
        controls = body.get("controls") or {}
        sensors = body.get("sensors") or {}
        phase = stove_phase(controls, sensors)
        frost_protection_running = sensors.get("statusFrostStarted") is True
        return cls(
            room_temperature=parse_temperature(sensors.get("inputRoomTemperature")),
            on=controls.get("onOff") is True,
            operating_mode=parse_operating_mode(controls.get("operatingMode")),
            target_temperature=parse_temperature(controls.get("targetTemperature")),
            phase=phase,
            frost_protection_running=frost_protection_running,
            pellet_consumption=parse_int(sensors.get("parameterFeedRateTotal")),
            runtime=parse_int(sensors.get("parameterRuntimePellets")),
            error_code=parse_int(sensors.get("statusError")),
            heating_power=parse_int(controls.get("heatingPower")),
            setback_temperature=parse_temperature(controls.get("setBackTemperature")),
            controls=dict(controls),
            sensors=dict(sensors),
        )

    @property
    def state(self) -> StoveState | None:
        """What RIKA's page shows: frost protection while a run is under way."""
        if self.frost_protection_running:
            return StoveState.FROST_PROTECTION
        return self.phase
