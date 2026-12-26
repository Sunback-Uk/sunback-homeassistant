"""SunBack's sensors: Live, the money and History."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, NAME
from .coordinator import SunBackCoordinator
from .data import CONTROL_SENSOR, EXTRA_SENSOR, MONTH_SENSORS, SENSORS, Sensor


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    coordinator: SunBackCoordinator = hass.data[DOMAIN][entry.entry_id]
    add(SunBackSensor(coordinator, entry, d) for d in SENSORS + MONTH_SENSORS)

    # The Control sensor only once SunBack says Control is open to the member, and the Octopus extra slot sensor only
    # once SunBack says they're on Intelligent Go with Octopus connected (at set-up or later, no restart needed)
    added: set[str] = set()

    def later() -> None:
        data = coordinator.data or {}
        for d, shown in ((CONTROL_SENSOR, data.get("control")), (EXTRA_SENSOR, data.get("octopus_extra"))):
            if shown and d.key not in added:
                added.add(d.key)
                add([SunBackSensor(coordinator, entry, d)])
    later()
    entry.async_on_unload(coordinator.async_add_listener(later))


class SunBackSensor(CoordinatorEntity[SunBackCoordinator], SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator: SunBackCoordinator, entry: ConfigEntry, d: Sensor) -> None:
        super().__init__(coordinator)
        self._d = d
        self._attr_unique_id = f"{entry.unique_id}_{d.key}"
        self._attr_name = d.name
        # Not for names (the name above wins): it's how the SunBack Live card finds this member's sensors whatever
        # their entity IDs are (Home Assistant shares translation_key with its pages)
        self._attr_translation_key = d.key
        self._attr_native_unit_of_measurement = d.unit
        self._attr_device_class = SensorDeviceClass(d.device_class) if d.device_class else None
        self._attr_state_class = SensorStateClass(d.state_class) if d.state_class else None
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, str(entry.unique_id))}, name=NAME, manufacturer=NAME, configuration_url="https://sunback.co.uk/#set-ha")

    @property
    def icon(self) -> str | None:
        return self._d.icon(self.coordinator.data) if callable(self._d.icon) else self._d.icon

    @property
    def native_value(self) -> Any:
        return self._d.value(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        return self._d.attrs(self.coordinator.data) if self._d.attrs else None
