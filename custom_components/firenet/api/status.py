"""The stove's state as read from /status, parsed into clean values."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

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


class StoveState(StrEnum):
    """What the stove is doing, as RIKA's own web page names it."""

    OFF = "off"
    STANDBY = "standby"
    EXTERNAL_REQUEST = "external_request"
    IGNITION = "ignition"
    STARTING_UP = "starting_up"
    RUNNING = "running"
    CLEAN = "clean"
    BIG_CLEAN = "big_clean"
    BURN_OFF = "burn_off"
    SPLIT_LOG_CHECK = "split_log_check"
    SPLIT_LOG_MODE = "split_log_mode"


_IDLE_SUB_STATES = {
    0: StoveState.OFF,
    1: StoveState.STANDBY,
    2: StoveState.EXTERNAL_REQUEST,
    3: StoveState.STANDBY,
}
_MAIN_STATES = {
    2: StoveState.IGNITION,
    3: StoveState.STARTING_UP,
    4: StoveState.RUNNING,
    6: StoveState.BURN_OFF,
    **dict.fromkeys((11, 13, 14, 16, 17, 50), StoveState.SPLIT_LOG_CHECK),
    **dict.fromkeys((20, 21), StoveState.SPLIT_LOG_MODE),
}


def stove_state(sensors: Mapping[str, Any]) -> StoveState | None:
    """RIKA's web-page algorithm over statusMainState / statusSubState.

    None for a combination the algorithm doesn't name.
    """
    main = sensors.get("statusMainState")
    sub = sensors.get("statusSubState")
    if main == 1:
        return _IDLE_SUB_STATES.get(sub)
    if main == 5:
        return StoveState.BIG_CLEAN if sub in (3, 4) else StoveState.CLEAN
    return _MAIN_STATES.get(main)


@dataclass(frozen=True)
class StoveStatus:
    """One read of a stove's /status.

    Parsed fields are what entities use. `controls` and `sensors` keep the raw
    objects: writes must send the whole `controls` back, and new fields can be
    parsed from them without changing the client.
    """

    stove_id: str
    name: str
    room_temperature: float | None
    state: StoveState | None
    pellet_consumption: int | None
    runtime: int | None
    error_code: int | None
    controls: Mapping[str, Any]
    sensors: Mapping[str, Any]

    @classmethod
    def from_json(cls, body: Mapping[str, Any]) -> StoveStatus:
        sensors = body.get("sensors") or {}
        return cls(
            stove_id=str(body.get("stoveID", "")),
            name=str(body.get("name", "")),
            room_temperature=parse_temperature(sensors.get("inputRoomTemperature")),
            state=stove_state(sensors),
            pellet_consumption=parse_int(sensors.get("parameterFeedRateTotal")),
            runtime=parse_int(sensors.get("parameterRuntimePellets")),
            error_code=parse_int(sensors.get("statusError")),
            controls=dict(body.get("controls") or {}),
            sensors=dict(sensors),
        )
