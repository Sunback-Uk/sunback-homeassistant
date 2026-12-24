"""Adding SunBack: the member pastes the key made in SunBack's Settings › Home Assistant."""
from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import SunBackApi, SunBackAuthError, SunBackError, SunBackNotPro, SunBackWait, key_ok
from .const import CONF_KEY, DOMAIN, NAME

SCHEMA = vol.Schema({vol.Required(CONF_KEY): str})


async def check_key(api: SunBackApi) -> tuple[str | None, str | None]:
    """(member tag, None) when SunBack accepts the key, else (None, error)."""
    try:
        data = await api.state()
    except SunBackAuthError:
        return None, "invalid_key"
    except SunBackNotPro:
        return None, "not_pro"
    except SunBackWait:
        return None, "wait"
    except SunBackError:
        return None, "cannot_connect"
    return str(data.get("member") or ""), None


class SunBackConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _check(self, key: str) -> tuple[str | None, str | None]:
        key = key.strip()
        if not key_ok(key):
            return None, "invalid_key"
        return await check_key(SunBackApi(async_get_clientsession(self.hass), key))

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            member, err = await self._check(user_input[CONF_KEY])
            if err:
                errors["base"] = err
            else:
                await self.async_set_unique_id(member)
                self._abort_if_unique_id_configured(updates={CONF_KEY: user_input[CONF_KEY].strip()})
                return self.async_create_entry(title=NAME, data={CONF_KEY: user_input[CONF_KEY].strip()})
        return self.async_show_form(step_id="user", data_schema=SCHEMA, errors=errors)

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            member, err = await self._check(user_input[CONF_KEY])
            entry = self._get_reauth_entry()
            if not err and member != entry.unique_id:
                err = "other_member"
            if err:
                errors["base"] = err
            else:
                return self.async_update_reload_and_abort(entry, data={CONF_KEY: user_input[CONF_KEY].strip()})
        return self.async_show_form(step_id="reauth_confirm", data_schema=SCHEMA, errors=errors)
