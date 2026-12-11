"""Changes to the stove's controls, in clean values."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from .status import OperatingMode


@dataclass(frozen=True, kw_only=True)
class ControlChanges:
    """The controls to change; a control left at None keeps its value."""

    on: bool | None = None
    operating_mode: OperatingMode | None = None
    # °C; Firenet only takes whole degrees.
    target_temperature: float | None = None
    # %, a whole number.
    heating_power: int | None = None
    # °C; whole degrees, like the target temperature.
    setback_temperature: float | None = None

    def to_wire(self) -> dict[str, Any]:
        """The changes as Firenet's control names and value shapes."""
        wire: dict[str, Any] = {}
        if self.on is not None:
            wire["onOff"] = self.on
        if self.operating_mode is not None:
            wire["operatingMode"] = int(self.operating_mode)
        if self.target_temperature is not None:
            wire["targetTemperature"] = _whole_degrees(self.target_temperature)
        if self.heating_power is not None:
            wire["heatingPower"] = int(self.heating_power)
        if self.setback_temperature is not None:
            wire["setBackTemperature"] = _whole_degrees(self.setback_temperature)
        return wire


def _whole_degrees(temperature: float) -> str:
    """A setpoint as Firenet takes it: a string of whole degrees.

    Firenet sends temperatures as strings, and expects them back so.
    Halves round up, as people expect (round() would make 22.5 → 22).
    """
    return str(math.floor(temperature + 0.5))
