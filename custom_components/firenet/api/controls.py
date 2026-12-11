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

    def to_wire(self) -> dict[str, Any]:
        """The changes as Firenet's control names and value shapes."""
        wire: dict[str, Any] = {}
        if self.on is not None:
            wire["onOff"] = self.on
        if self.operating_mode is not None:
            wire["operatingMode"] = int(self.operating_mode)
        if self.target_temperature is not None:
            # Firenet sends temperatures as strings, and expects them back so.
            # Halves round up, as people expect (round() would make 22.5 → 22).
            whole_degrees = math.floor(self.target_temperature + 0.5)
            wire["targetTemperature"] = str(whole_degrees)
        if self.heating_power is not None:
            wire["heatingPower"] = int(self.heating_power)
        return wire
