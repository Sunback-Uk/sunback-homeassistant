"""Test setup. When Home Assistant itself isn't installed (it doesn't install on Python 3.15 yet), a small stand-in
for the parts the integration uses is put in its place, so the config flow, coordinator, sensors, statistics and
services are still exercised. Run from the homeassistant folder:  python -m pytest -q
"""
from __future__ import annotations

import enum
import pathlib
import sys
import types
from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    import homeassistant  # noqa: F401
    REAL_HA = True
except ImportError:
    REAL_HA = False


def _mod(name: str, **attrs: Any) -> types.ModuleType:
    m = types.ModuleType(name)
    m.__dict__.update(attrs)
    sys.modules[name] = m
    return m


if not REAL_HA:
    T = TypeVar("T")

    class HomeAssistantError(Exception):
        pass

    class ConfigEntryAuthFailed(HomeAssistantError):
        pass

    class UpdateFailed(Exception):
        pass

    class Services:
        def __init__(self) -> None:
            self.handlers: dict[tuple[str, str], Any] = {}

        def has_service(self, domain: str, name: str) -> bool:
            return (domain, name) in self.handlers

        def async_register(self, domain: str, name: str, fn: Any, schema: Any = None, supports_response: Any = None) -> None:
            self.handlers[(domain, name)] = (fn, schema)

        def async_remove(self, domain: str, name: str) -> None:
            self.handlers.pop((domain, name), None)

    class ConfigEntries:
        def __init__(self) -> None:
            self.forwarded: list[Any] = []

        async def async_forward_entry_setups(self, entry: Any, platforms: Any) -> None:
            self.forwarded.append((entry, platforms))

        async def async_unload_platforms(self, entry: Any, platforms: Any) -> bool:
            return True

    class HomeAssistant:
        def __init__(self) -> None:
            self.data: dict[str, Any] = {}
            self.services = Services()
            self.config_entries = ConfigEntries()
            self.session: Any = None

    @dataclass
    class ServiceCall:
        data: dict[str, Any] = field(default_factory=dict)

    class SupportsResponse(enum.Enum):
        NONE = "none"
        OPTIONAL = "optional"

    class DataUpdateCoordinator(Generic[T]):
        def __init__(self, hass: Any, logger: Any, name: str, update_interval: Any) -> None:
            self.hass, self.name, self.update_interval = hass, name, update_interval
            self.data: Any = None
            self.listeners: list[Any] = []
            self.last_update_success = True

        def __class_getitem__(cls, item: Any) -> Any:
            return cls

        async def async_refresh(self) -> None:
            try:
                self.data = await self._async_update_data()
                self.last_update_success = True
            except UpdateFailed:
                self.last_update_success = False
            for f in self.listeners:
                f()

        async def async_config_entry_first_refresh(self) -> None:
            self.data = await self._async_update_data()

        def async_add_listener(self, f: Any) -> Any:
            self.listeners.append(f)
            return lambda: self.listeners.remove(f)

    class CoordinatorEntity(Generic[T]):
        def __init__(self, coordinator: Any) -> None:
            self.coordinator = coordinator

        def __class_getitem__(cls, item: Any) -> Any:
            return cls

    class SensorEntity:
        pass

    class SensorDeviceClass(str, enum.Enum):
        POWER = "power"
        BATTERY = "battery"
        ENERGY = "energy"
        MONETARY = "monetary"
        DURATION = "duration"
        TEMPERATURE = "temperature"

    class SensorStateClass(str, enum.Enum):
        MEASUREMENT = "measurement"
        TOTAL = "total"
        TOTAL_INCREASING = "total_increasing"

    class Platform(str, enum.Enum):
        SENSOR = "sensor"

    class AbortFlow(Exception):
        def __init__(self, reason: str) -> None:
            super().__init__(reason)
            self.reason = reason

    @dataclass
    class ConfigEntry:
        data: dict[str, Any]
        unique_id: str | None = None
        entry_id: str = "e1"
        unloads: list[Any] = field(default_factory=list)

        def async_on_unload(self, f: Any) -> None:
            self.unloads.append(f)

    class ConfigFlow:
        existing: list[ConfigEntry] = []

        def __init_subclass__(cls, domain: str | None = None, **kw: Any) -> None:
            super().__init_subclass__(**kw)
            cls.domain = domain

        def __init__(self) -> None:
            self.hass: Any = None
            self.unique_id: str | None = None
            self.reauth_entry: ConfigEntry | None = None

        async def async_set_unique_id(self, uid: str | None) -> None:
            self.unique_id = uid

        def _abort_if_unique_id_configured(self, updates: dict[str, Any] | None = None) -> None:
            for e in self.existing:
                if e.unique_id == self.unique_id:
                    if updates:
                        e.data.update(updates)
                    raise AbortFlow("already_configured")

        def _get_reauth_entry(self) -> ConfigEntry:
            assert self.reauth_entry is not None
            return self.reauth_entry

        def async_show_form(self, step_id: str, data_schema: Any = None, errors: dict[str, str] | None = None) -> dict[str, Any]:
            return {"type": "form", "step_id": step_id, "errors": errors or {}}

        def async_create_entry(self, title: str, data: dict[str, Any]) -> dict[str, Any]:
            return {"type": "create_entry", "title": title, "data": data, "unique_id": self.unique_id}

        def async_update_reload_and_abort(self, entry: ConfigEntry, data: dict[str, Any]) -> dict[str, Any]:
            entry.data = data
            return {"type": "abort", "reason": "reauth_successful"}

    @dataclass
    class StatisticMetaData:
        has_mean: bool
        has_sum: bool
        name: str
        source: str
        statistic_id: str
        unit_of_measurement: str

    @dataclass
    class StatisticData:
        start: Any
        state: float
        sum: float

    written: list[Any] = []

    def async_add_external_statistics(hass: Any, meta: Any, rows: Any) -> None:
        written.append((meta, list(rows)))

    def DeviceInfo(**kw: Any) -> dict[str, Any]:  # noqa: N802
        return kw

    _mod("homeassistant")
    _mod("homeassistant.core", HomeAssistant=HomeAssistant, ServiceCall=ServiceCall, SupportsResponse=SupportsResponse)
    _mod("homeassistant.exceptions", HomeAssistantError=HomeAssistantError, ConfigEntryAuthFailed=ConfigEntryAuthFailed)
    _mod("homeassistant.const", Platform=Platform)
    _mod("homeassistant.config_entries", ConfigEntry=ConfigEntry, ConfigFlow=ConfigFlow, ConfigFlowResult=dict, AbortFlow=AbortFlow)
    _mod("homeassistant.helpers")
    _mod("homeassistant.helpers.update_coordinator", DataUpdateCoordinator=DataUpdateCoordinator, UpdateFailed=UpdateFailed, CoordinatorEntity=CoordinatorEntity)
    _mod("homeassistant.helpers.aiohttp_client", async_get_clientsession=lambda hass: hass.session)
    _mod("homeassistant.helpers.config_validation", string=str)
    _mod("homeassistant.helpers.device_registry", DeviceInfo=DeviceInfo)
    _mod("homeassistant.helpers.entity_platform", AddEntitiesCallback=Any)
    _mod("homeassistant.components")
    _mod("homeassistant.components.sensor", SensorEntity=SensorEntity, SensorDeviceClass=SensorDeviceClass, SensorStateClass=SensorStateClass)
    _mod("homeassistant.components.recorder")
    _mod("homeassistant.components.recorder.models", StatisticMetaData=StatisticMetaData, StatisticData=StatisticData)
    _mod("homeassistant.components.recorder.statistics", async_add_external_statistics=async_add_external_statistics, written=written)
