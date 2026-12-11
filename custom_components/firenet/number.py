"""The stove's adjustable numbers."""

from __future__ import annotations

from homeassistant.components.number import (
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import FirenetConfigEntry
from .entity import FirenetEntity

# Writes go one at a time: each sends the whole controls object back.
PARALLEL_UPDATES = 1

HEATING_POWER = NumberEntityDescription(
    key="heating_power",
    translation_key="heating_power",
    native_min_value=30,
    native_max_value=100,
    native_step=5,
    native_unit_of_measurement=PERCENTAGE,
    mode=NumberMode.SLIDER,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FirenetConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([FirenetHeatingPower(entry.runtime_data, HEATING_POWER)])


class FirenetHeatingPower(FirenetEntity, NumberEntity):
    """The power (%) the stove burns at in Manual and Automatic."""

    @property
    def native_value(self) -> int | None:
        return self.coordinator.data.heating_power

    async def async_set_native_value(self, value: float) -> None:
        # Firenet keeps heating power as a whole number.
        await self.async_write_controls(heatingPower=int(value))
