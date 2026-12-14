"""The stove's thermostat."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityDescription,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import FirenetConfigEntry
from .api import ControlChanges, OperatingMode, StoveState
from .entity import FirenetEntity

# Writes go one at a time: each sends the whole controls object back.
PARALLEL_UPDATES = 1

CLIMATE = ClimateEntityDescription(key="climate", name=None, translation_key="climate")

# Presets are Firenet's operating modes, bake mode aside.
PRESETS = {
    OperatingMode.MANUAL: "manual",
    OperatingMode.AUTOMATIC: "automatic",
    OperatingMode.COMFORT: "comfort",
}
OPERATING_MODES = {preset: mode for mode, preset in PRESETS.items()}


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
    _attr_target_temperature_step = 1

    @property
    def supported_features(self) -> ClimateEntityFeature:
        """The target temperature only in Comfort: the stove ignores it otherwise."""
        features = (
            ClimateEntityFeature.TURN_ON
            | ClimateEntityFeature.TURN_OFF
            | ClimateEntityFeature.PRESET_MODE
        )
        if self.coordinator.data.operating_mode == OperatingMode.COMFORT:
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
    def hvac_action(self) -> HVACAction:
        """Heating only while the stove is burning, so the graph shades the fire."""
        status = self.coordinator.data
        if not (status.on or status.frost_protection_running):
            return HVACAction.OFF
        if status.phase == StoveState.OFF:
            return HVACAction.OFF
        if status.phase is not None and status.phase.burning:
            return HVACAction.HEATING
        return HVACAction.IDLE

    @property
    def preset_mode(self) -> str | None:
        """Firenet's operating mode; None for bake mode or an unknown one."""
        mode = self.coordinator.data.operating_mode
        return None if mode is None else PRESETS.get(mode)

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        await self.coordinator.async_write(
            ControlChanges(on=hvac_mode == HVACMode.HEAT)
        )

    async def async_set_temperature(self, **kwargs: Any) -> None:
        await self.coordinator.async_write(
            ControlChanges(target_temperature=kwargs[ATTR_TEMPERATURE])
        )

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        await self.coordinator.async_write(
            ControlChanges(operating_mode=OPERATING_MODES[preset_mode])
        )

    async def async_turn_on(self) -> None:
        await self.async_set_hvac_mode(HVACMode.HEAT)

    async def async_turn_off(self) -> None:
        await self.async_set_hvac_mode(HVACMode.OFF)
