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


class StoveState(StrEnum):
    """What the stove is doing, as RIKA's own web page names it."""

    STARTING_UP = "starting_up"


def stove_state(sensors: Mapping[str, Any]) -> StoveState | None:
    """RIKA's web-page algorithm over statusMainState / statusSubState."""
    if sensors.get("statusMainState") == 3:
        return StoveState.STARTING_UP
    return None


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
            controls=dict(body.get("controls") or {}),
            sensors=dict(sensors),
        )
