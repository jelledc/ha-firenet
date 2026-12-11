"""The stove's state as read from /status, parsed into clean values."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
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
    on: bool
    controls: Mapping[str, Any]
    sensors: Mapping[str, Any]

    @classmethod
    def from_json(cls, body: Mapping[str, Any]) -> StoveStatus:
        controls = body.get("controls") or {}
        sensors = body.get("sensors") or {}
        return cls(
            stove_id=str(body.get("stoveID", "")),
            name=str(body.get("name", "")),
            room_temperature=parse_temperature(sensors.get("inputRoomTemperature")),
            on=controls.get("onOff") is True,
            controls=dict(controls),
            sensors=dict(sensors),
        )
