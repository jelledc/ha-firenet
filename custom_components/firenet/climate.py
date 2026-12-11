"""The stove's thermostat."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityDescription,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import FirenetConfigEntry
from .entity import FirenetEntity

# Writes go one at a time: each sends the whole controls object back.
PARALLEL_UPDATES = 1

CLIMATE = ClimateEntityDescription(key="climate", name=None, translation_key="climate")

# Firenet's operating modes, by `operatingMode` value.
PRESETS = {0: "manual", 1: "automatic", 2: "comfort"}
OPERATING_MODES = {preset: mode for mode, preset in PRESETS.items()}
# The only mode in which the stove regulates to `targetTemperature`.
COMFORT = 2


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FirenetConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([FirenetClimate(entry.runtime_data, CLIMATE)])


class FirenetClimate(FirenetEntity, ClimateEntity):
    """Heat or Off by the stove's on/off; presets are Firenet's operating modes."""

    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT]
    _attr_preset_modes = list(PRESETS.values())
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = 14
    _attr_max_temp = 28
    _attr_target_temperature_step = 0.5

    @property
    def supported_features(self) -> ClimateEntityFeature:
        """The target temperature only in Comfort: the stove ignores it otherwise."""
        features = (
            ClimateEntityFeature.TURN_ON
            | ClimateEntityFeature.TURN_OFF
            | ClimateEntityFeature.PRESET_MODE
        )
        if self.coordinator.data.operating_mode == COMFORT:
            features |= ClimateEntityFeature.TARGET_TEMPERATURE
        return features

    @property
    def target_temperature(self) -> float | None:
        return self.coordinator.data.target_temperature

    @property
    def current_temperature(self) -> float | None:
        return self.coordinator.data.room_temperature

    @property
    def hvac_mode(self) -> HVACMode:
        return HVACMode.HEAT if self.coordinator.data.on else HVACMode.OFF

    @property
    def preset_mode(self) -> str | None:
        """Firenet's operating mode; None for one outside 0-2 (e.g. 3, bake)."""
        return PRESETS.get(self.coordinator.data.operating_mode)

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        await self.async_write_controls(onOff=hvac_mode == HVACMode.HEAT)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        # Firenet takes the setpoint as a string, in half degrees.
        half_degrees = round(kwargs[ATTR_TEMPERATURE] * 2) / 2
        await self.async_write_controls(targetTemperature=f"{half_degrees:g}")

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        await self.async_write_controls(operatingMode=OPERATING_MODES[preset_mode])

    async def async_turn_on(self) -> None:
        await self.async_set_hvac_mode(HVACMode.HEAT)

    async def async_turn_off(self) -> None:
        await self.async_set_hvac_mode(HVACMode.OFF)
