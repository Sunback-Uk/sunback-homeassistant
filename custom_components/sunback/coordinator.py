"""Asks SunBack for the member's figures once a minute or so (SunBack allows one call a minute per key)."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import SunBackApi, SunBackAuthError, SunBackError, SunBackNotPro, SunBackWait
from .const import DOMAIN, POLL_SECONDS
from .data import history_key, next_poll

_LOGGER = logging.getLogger(__name__)


class SunBackCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """The member's latest figures from SunBack."""

    def __init__(self, hass: HomeAssistant, api: SunBackApi) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=next_poll(None, POLL_SECONDS))
        self.api = api
        self.history_seen: str | None = None

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            try:
                data = await self.api.state()
            except SunBackWait as err:
                if self.data is not None:
                    raise
                # First figures straight after setting up: checking the key used this minute's call, so wait it out
                # once (at most a minute) rather than failing the setup
                await asyncio.sleep(min(max(err.retry, 1), 61))
                data = await self.api.state()
        except SunBackAuthError as err:
            # Revoked, replaced by a new key, or wrong: Home Assistant asks the member for the new one
            raise ConfigEntryAuthFailed("SunBack doesn't accept this key any more. Make a new one in SunBack's Settings › Home Assistant.") from err
        except SunBackNotPro as err:
            raise UpdateFailed("Your SunBack Pro has ended, so SunBack isn't sending figures to Home Assistant.") from err
        except SunBackWait:
            # Asked again inside the minute (Home Assistant restarted, say): keep the last figures
            if self.data is not None:
                return self.data
            raise UpdateFailed("SunBack asked to wait a minute")
        except SunBackError as err:
            raise UpdateFailed(str(err)) from err
        self.update_interval = next_poll(data, POLL_SECONDS)
        return data

    def history_changed(self) -> bool:
        """Whether History's totals are new since they were last written to statistics."""
        k = history_key(self.data)
        if k == self.history_seen:
            return False
        self.history_seen = k
        return True
