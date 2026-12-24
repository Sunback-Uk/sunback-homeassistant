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
from .data import MONTH_SENSORS, SENSORS, Sensor


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, add: AddEntitiesCallback) -> None:
    coordinator: SunBackCoordinator = hass.data[DOMAIN][entry.entry_id]
    add(SunBackSensor(coordinator, entry, d) for d in SENSORS + MONTH_SENSORS)


class SunBackSensor(CoordinatorEntity[SunBackCoordinator], SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator: SunBackCoordinator, entry: ConfigEntry, d: Sensor) -> None:
        super().__init__(coordinator)
        self._d = d
        self._attr_unique_id = f"{entry.unique_id}_{d.key}"
        self._attr_name = d.name
        self._attr_native_unit_of_measurement = d.unit
        self._attr_device_class = SensorDeviceClass(d.device_class) if d.device_class else None
        self._attr_state_class = SensorStateClass(d.state_class) if d.state_class else None
        self._attr_icon = d.icon
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, str(entry.unique_id))}, name=NAME, manufacturer=NAME, configuration_url="https://sunback.co.uk/#set-ha")

    @property
    def native_value(self) -> Any:
        return self._d.value(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        return self._d.attrs(self.coordinator.data) if self._d.attrs else None
