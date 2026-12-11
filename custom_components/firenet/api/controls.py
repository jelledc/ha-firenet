"""Changes to the stove's controls, in clean values."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .status import OperatingMode


@dataclass(frozen=True, kw_only=True)
class ControlChanges:
    """The controls to change; a control left at None keeps its value."""

    on: bool | None = None
    operating_mode: OperatingMode | None = None
    # °C; Firenet keeps it in half degrees.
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
            half_degrees = round(self.target_temperature * 2) / 2
            wire["targetTemperature"] = f"{half_degrees:g}"
        if self.heating_power is not None:
            wire["heatingPower"] = int(self.heating_power)
        return wire
