from __future__ import annotations

from collections import Counter
from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import StatusCoordinator
from .entity import StatusEntity

def _key(comp: dict[str, Any]) -> str:
    """Names repeat on some pages, so prefer the page's own ID."""
    return str(comp.get("id") or comp.get("name"))

def _unique_id(entry: ConfigEntry, key: str) -> str:
    return f"{entry.entry_id}_comp_{key}"

def _migrate_name_based_ids(hass: HomeAssistant, entry: ConfigEntry, components: list[dict[str, Any]]) -> None:
    """Up to 0.6.2 a name's only sensor followed the first component with that name."""
    registry = er.async_get(hass)
    for comp in components:
        old, new = _unique_id(entry, comp["name"]), _unique_id(entry, _key(comp))
        entity_id = registry.async_get_entity_id("sensor", DOMAIN, old)
        if entity_id and old != new and not registry.async_get_entity_id("sensor", DOMAIN, new):
            registry.async_update_entity(entity_id, new_unique_id=new)

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback):
    coordinator: StatusCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities = [OverallStatusSensor(coordinator, entry)]
    components = coordinator.data.get("components", [])
    _migrate_name_based_ids(hass, entry, components)
    names = Counter(comp["name"] for comp in components)
    for comp in components:
        name = comp["name"]
        if names[name] > 1 and comp.get("group"):
            name = f"{comp['group']} {name}"
        entities.append(ComponentStatusSensor(coordinator, entry, _key(comp), name))
    async_add_entities(entities)

class OverallStatusSensor(StatusEntity, SensorEntity):
    _attr_name = "Overall"
    _attr_icon = "mdi:cloud-check-variant"

    def __init__(self, coordinator: StatusCoordinator, entry: ConfigEntry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_overall"

    @property
    def native_value(self):
        return self.coordinator.data.get("overall")

    @property
    def extra_state_attributes(self):
        last_refresh = getattr(self.coordinator, "last_update_success_time", None)
        last_success = getattr(self.coordinator, "last_update_success", None)
        return {
            "raw_status": self.coordinator.data.get("overall_raw"),
            "severity": self.coordinator.data.get("severity"),
            "components": len(self.coordinator.data.get("components", [])),
            "failed_polls": self.coordinator.failed_polls,
            "last_refresh": last_refresh.isoformat() if last_refresh else None,
            "last_update_success": last_success,
            "last_update_success_time": last_refresh.isoformat() if last_refresh else None,
        }

class ComponentStatusSensor(StatusEntity, SensorEntity):
    _attr_icon = "mdi:checkbox-blank-circle-outline"

    def __init__(self, coordinator: StatusCoordinator, entry: ConfigEntry, key: str, name: str):
        super().__init__(coordinator, entry)
        self._key = key
        self._attr_name = name
        self._attr_unique_id = _unique_id(entry, key)

    @property
    def native_value(self):
        comp = self._find()
        return comp.get("status") if comp else None

    @property
    def extra_state_attributes(self):
        comp = self._find()
        last_refresh = getattr(self.coordinator, "last_update_success_time", None)
        last_success = getattr(self.coordinator, "last_update_success", None)
        return {
            **(comp or {}),
            "last_refresh": last_refresh.isoformat() if last_refresh else None,
            "last_update_success": last_success,
            "last_update_success_time": last_refresh.isoformat() if last_refresh else None,
        }

    def _find(self):
        for comp in self.coordinator.data.get("components", []):
            if _key(comp) == self._key:
                return comp
        return None
