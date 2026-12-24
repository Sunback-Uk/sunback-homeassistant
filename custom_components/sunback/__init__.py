"""SunBack for Home Assistant (23-Dec-2026): a SunBack Pro member's live power, savings, payback and History.

The figures come from SunBack (sunback.co.uk), which reads the member's inverter only as often as it allows, so
Home Assistant never uses up the inverter cloud's allowance. Control's quick actions are services that work only
once SunBack opens Control to members.
"""
from __future__ import annotations

import logging

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import SunBackApi, SunBackError, SunBackRefused
from .const import CONF_KEY, CONTROL_DURATIONS, CONTROL_KINDS, DOMAIN
from .coordinator import SunBackCoordinator

PLATFORMS = [Platform.SENSOR]

CONTROL_SCHEMA = vol.Schema({
    vol.Required("kind"): vol.In(CONTROL_KINDS),
    vol.Optional("pct"): vol.All(vol.Coerce(int), vol.Range(min=0, max=100)),
    vol.Optional("duration", default="hour"): vol.In(CONTROL_DURATIONS),
    vol.Optional("entry_id"): cv.string,
})

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator = SunBackCoordinator(hass, SunBackApi(async_get_clientsession(hass), entry.data[CONF_KEY]))
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    def history() -> None:
        if coordinator.data and coordinator.history_changed():
            try:
                from .statistics import write_history
                write_history(hass, coordinator.data)
            except ImportError:  # no recorder
                pass
            except Exception:  # noqa: BLE001  statistics are extra: never stop the sensors working
                _LOGGER.exception("Couldn't write SunBack's History to statistics")
    history()
    entry.async_on_unload(coordinator.async_add_listener(history))

    if not hass.services.has_service(DOMAIN, "control"):
        async def control(call: ServiceCall) -> dict:
            coords = hass.data.get(DOMAIN, {})
            c = coords.get(call.data.get("entry_id")) if call.data.get("entry_id") else next(iter(coords.values()), None)
            if c is None:
                raise HomeAssistantError("SunBack isn't set up")
            # SunBack checks again, but there's no point asking while it says Control isn't open
            if not (c.data or {}).get("control"):
                raise HomeAssistantError("Control from Home Assistant isn't open yet. SunBack will say on What's new when it is.")
            try:
                return await c.api.control(call.data["kind"], call.data.get("pct"), call.data.get("duration"))
            except SunBackRefused as err:
                raise HomeAssistantError(str(err)) from err
            except SunBackError as err:
                raise HomeAssistantError(f"SunBack couldn't make the change: {err}") from err
        hass.services.async_register(DOMAIN, "control", control, schema=CONTROL_SCHEMA, supports_response=SupportsResponse.OPTIONAL)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        if not hass.data[DOMAIN]:
            hass.services.async_remove(DOMAIN, "control")
    return ok
