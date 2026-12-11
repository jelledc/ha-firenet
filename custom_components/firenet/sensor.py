"""Firenet sensors."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.typing import StateType

from . import FirenetConfigEntry
from .api import StoveState, StoveStatus
from .entity import FirenetEntity


@dataclass(frozen=True, kw_only=True)
class FirenetSensorEntityDescription(SensorEntityDescription):
    """A sensor whose value is read from the parsed status."""

    value_fn: Callable[[StoveStatus], StateType]


SENSORS: tuple[FirenetSensorEntityDescription, ...] = (
    FirenetSensorEntityDescription(
        key="room_temperature",
        translation_key="room_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value_fn=lambda status: status.room_temperature,
    ),
    FirenetSensorEntityDescription(
        key="status",
        translation_key="status",
        device_class=SensorDeviceClass.ENUM,
        options=[state.value for state in StoveState],
        value_fn=lambda status: status.state,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FirenetConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        FirenetSensor(coordinator, description) for description in SENSORS
    )


class FirenetSensor(FirenetEntity, SensorEntity):
    entity_description: FirenetSensorEntityDescription

    @property
    def native_value(self) -> StateType:
        return self.entity_description.value_fn(self.coordinator.data)
