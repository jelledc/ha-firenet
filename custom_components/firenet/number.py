"""The stove's adjustable numbers."""

from __future__ import annotations

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import PERCENTAGE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import FirenetConfigEntry
from .api import ControlChanges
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

SETBACK_TEMPERATURE = NumberEntityDescription(
    key="setback_temperature",
    translation_key="setback_temperature",
    device_class=NumberDeviceClass.TEMPERATURE,
    # As the Firenet app allows, in whole degrees like the target temperature.
    native_min_value=12,
    native_max_value=20,
    native_step=1,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FirenetConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        [
            FirenetHeatingPower(coordinator, HEATING_POWER),
            FirenetSetbackTemperature(coordinator, SETBACK_TEMPERATURE),
        ]
    )


class FirenetHeatingPower(FirenetEntity, NumberEntity):
    """The power (%) the stove burns at in Manual and Automatic."""

    @property
    def native_value(self) -> int | None:
        return self.coordinator.data.heating_power

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_write(ControlChanges(heating_power=int(value)))


class FirenetSetbackTemperature(FirenetEntity, NumberEntity):
    """The lower room temperature Comfort keeps outside the heating times."""

    @property
    def native_value(self) -> float | None:
        return self.coordinator.data.setback_temperature

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_write(ControlChanges(setback_temperature=value))
