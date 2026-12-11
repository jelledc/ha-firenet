"""Base class shared by all Firenet entities."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import FirenetCoordinator


class FirenetEntity(CoordinatorEntity[FirenetCoordinator]):
    """An entity of the stove, with unique ID `{stove_id}_{description.key}`."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: FirenetCoordinator, description: EntityDescription
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        stove = coordinator.stove
        self._attr_unique_id = f"{stove.id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, stove.id)},
            manufacturer=MANUFACTURER,
            name=stove.name,
        )

    async def async_write_controls(self, **changes: Any) -> None:
        """Send `changes` (Firenet control names) to the stove.

        Raises HomeAssistantError if Firenet doesn't accept them.
        """
        await self.coordinator.async_write(changes)
