from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import StatusCoordinator


class StatusEntity(CoordinatorEntity[StatusCoordinator]):
    """An entity on its service's device; Home Assistant prefixes names with the device's."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: StatusCoordinator, entry: ConfigEntry):
        super().__init__(coordinator)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            entry_type=DeviceEntryType.SERVICE,
        )
