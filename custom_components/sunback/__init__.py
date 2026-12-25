"""SunBack for Home Assistant (23-Dec-2026): a SunBack Pro member's live power, savings, payback and History.

The figures come from SunBack (sunback.co.uk), which reads the member's inverter only as often as it allows, so
Home Assistant never uses up the inverter cloud's allowance. Control's quick actions are services that work only
once SunBack opens Control to members.
"""
from __future__ import annotations

import logging
from pathlib import Path

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import SunBackApi, SunBackError, SunBackRefused
from .const import CONF_KEY, CONTROL_DURATIONS, CONTROL_KINDS, DOMAIN, FRONTEND_FILES, STATIC_URL, VERSION
from .coordinator import SunBackCoordinator

PLATFORMS = [Platform.SENSOR]

CONTROL_SCHEMA = vol.Schema({
    vol.Required("kind"): vol.In(CONTROL_KINDS),
    vol.Optional("pct"): vol.All(vol.Coerce(int), vol.Range(min=0, max=100)),
    vol.Optional("duration", default="hour"): vol.In(CONTROL_DURATIONS),
    vol.Optional("entry_id"): cv.string,
})

_LOGGER = logging.getLogger(__name__)


async def _frontend(hass: HomeAssistant) -> None:
    """SunBack's own icons (sunback:solar, sunback:grid, ...) and the SunBack Live card: served once, and loaded with
    Home Assistant's pages (no dashboard resource to add by hand)."""
    if hass.data.get("sunback_frontend"):
        return
    hass.data["sunback_frontend"] = True
    try:
        from homeassistant.components.frontend import add_extra_js_url
        from homeassistant.components.http import StaticPathConfig
        folder = Path(__file__).parent / "frontend"
        await hass.http.async_register_static_paths([StaticPathConfig(f"{STATIC_URL}/{f}", str(folder / f), True) for f in FRONTEND_FILES])
        for f in FRONTEND_FILES:
            add_extra_js_url(hass, f"{STATIC_URL}/{f}?v={VERSION}")
    except Exception:  # noqa: BLE001  icons and the card are extra: never stop the sensors working
        _LOGGER.exception("Couldn't load SunBack's icons and Live card")


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    await _frontend(hass)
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
