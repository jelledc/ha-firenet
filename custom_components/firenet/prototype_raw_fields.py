"""PROTOTYPE — throwaway, lives only on branch prototype/all-fields.

Question: how does every field Firenet's /status returns react while the stove
runs? Exposes one read-only sensor per field (numbers get a history graph) and
logs every field that changes between polls to home-assistant.log, prefixed
"PROTOTYPE change".
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER

_LOGGER = logging.getLogger(__name__)

# Identity, not data.
_SKIP = {"name", "stoveID"}


def _flatten(body: dict[str, Any]) -> dict[str, Any]:
    """{"sensors.inputFlameTemperature": 422, "lastSeenMinutes": 0, ...}"""
    flat: dict[str, Any] = {}
    for key, value in body.items():
        if key in _SKIP:
            continue
        if isinstance(value, dict):
            for sub, sub_value in value.items():
                flat[f"{key}.{sub}"] = sub_value
        else:
            flat[key] = value
    return flat


def _is_numeric(path: str, value: Any) -> bool:
    # Schedules like "08002359" look numeric but are text.
    if isinstance(value, bool) or "heatingTime" in path:
        return False
    if isinstance(value, int | float):
        return True
    if isinstance(value, str):
        try:
            float(value)
        except ValueError:
            return False
        return True
    return False


def async_setup_raw_fields(coordinator, entry, async_add_entities) -> None:
    flat = _flatten(coordinator.data.raw)
    async_add_entities(
        RawFieldSensor(coordinator, path, _is_numeric(path, value))
        for path, value in flat.items()
    )

    previous = dict(flat)

    @callback
    def _log_changes() -> None:
        if coordinator.data is None:
            return
        current = _flatten(coordinator.data.raw)
        for path in sorted(current.keys() | previous.keys()):
            old, new = previous.get(path), current.get(path)
            if old != new:
                _LOGGER.warning("PROTOTYPE change %s: %r -> %r", path, old, new)
        previous.clear()
        previous.update(current)

    entry.async_on_unload(coordinator.async_add_listener(_log_changes))


class RawFieldSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, path: str, numeric: bool) -> None:
        super().__init__(coordinator)
        self._path = path
        self._numeric = numeric
        stove = coordinator.stove
        self._attr_name = f"raw {path}"
        self._attr_unique_id = f"{stove.id}_prototype_raw_{path}"
        if numeric:
            self._attr_state_class = SensorStateClass.MEASUREMENT
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, stove.id)},
            manufacturer=MANUFACTURER,
            name=stove.name,
        )

    @property
    def native_value(self):
        value = _flatten(self.coordinator.data.raw).get(self._path)
        if value is None:
            return None
        if self._numeric:
            try:
                return float(value)
            except (TypeError, ValueError):
                return None
        return str(value)
