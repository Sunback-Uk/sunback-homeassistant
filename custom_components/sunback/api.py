"""SunBack's ha function, from Home Assistant: the member's figures, and Control's quick actions (when open)."""
from __future__ import annotations

import asyncio
from typing import Any

import aiohttp

from .const import API_URL, KEY_LENGTH, KEY_PREFIX, PUBLISHABLE_KEY


class SunBackError(Exception):
    """SunBack couldn't be reached, or answered with an error."""


class SunBackAuthError(SunBackError):
    """The key is wrong, revoked or replaced by a newer one."""


class SunBackNotPro(SunBackError):
    """The member's Pro has ended."""


class SunBackWait(SunBackError):
    """Asked again within a minute: wait this many seconds."""

    def __init__(self, retry: int) -> None:
        super().__init__(f"wait {retry} s")
        self.retry = retry


class SunBackRefused(SunBackError):
    """A Control request SunBack refused, with its message for the member."""


def key_ok(key: str) -> bool:
    """Whether it looks like a SunBack key: sbha_ and 43 letters, digits, - or _."""
    key = (key or "").strip()
    rest = key[len(KEY_PREFIX):]
    return key.startswith(KEY_PREFIX) and len(key) == KEY_LENGTH and all(c.isalnum() or c in "-_" for c in rest) and rest.isascii()


class SunBackApi:
    """Calls SunBack with the member's key."""

    def __init__(self, session: aiohttp.ClientSession, key: str, url: str = API_URL) -> None:
        self._session = session
        self._key = key.strip()
        self._url = url

    async def _post(self, body: dict[str, Any]) -> dict[str, Any]:
        headers = {"x-sunback-key": self._key, "apikey": PUBLISHABLE_KEY, "Content-Type": "application/json"}
        try:
            async with self._session.post(self._url, json=body, headers=headers, timeout=aiohttp.ClientTimeout(total=60)) as res:
                try:
                    data = await res.json(content_type=None)
                except (aiohttp.ContentTypeError, ValueError):
                    data = {}
                if not isinstance(data, dict):
                    data = {}
                if res.status == 401:
                    raise SunBackAuthError(data.get("reason", "key"))
                if res.status == 403 and data.get("reason") == "pro":
                    raise SunBackNotPro("pro")
                if res.status == 429:
                    raise SunBackWait(int(data.get("retry") or res.headers.get("Retry-After") or 60))
                if res.status >= 400 or not data.get("ok"):
                    if body.get("action") == "control" and data.get("message"):
                        raise SunBackRefused(str(data["message"]))
                    raise SunBackError(f"SunBack answered {res.status}: {data.get('reason', 'error')}")
                return data
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise SunBackError(f"Couldn't reach SunBack: {err}") from err

    async def state(self) -> dict[str, Any]:
        """Live, the money and History (SunBack reads the inverter only as often as it allows)."""
        return await self._post({"action": "state"})

    async def control(self, kind: str, pct: int | None = None, duration: str | None = None) -> dict[str, Any]:
        """A quick action through SunBack's Control, with its terms, checks and log."""
        body: dict[str, Any] = {"action": "control", "kind": kind}
        if pct is not None:
            body["pct"] = pct
        if duration is not None:
            body["duration"] = duration
        return await self._post(body)
