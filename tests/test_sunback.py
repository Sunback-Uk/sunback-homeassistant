"""SunBack for Home Assistant: the client against a stand-in for SunBack's ha function, the sensors and statistics
from what the server really sends (fixtures/state.json, made by make_fixture.ts from the server's own code), the
config flow, the coordinator and the Control service (off until SunBack opens it)."""
from __future__ import annotations

import asyncio
import copy
import json
import pathlib
from datetime import datetime, timedelta

import aiohttp
import pytest
from aiohttp import web

from custom_components.sunback import api as sb_api
from custom_components.sunback.api import SunBackApi, SunBackAuthError, SunBackError, SunBackNotPro, SunBackRefused, SunBackWait, key_ok
from custom_components.sunback.const import CONF_KEY, POLL_SECONDS, PUBLISHABLE_KEY
from custom_components.sunback.data import MONTH_SENSORS, SENSORS, UK, history_key, last_month, next_poll, statistics_rows

STATE = json.loads((pathlib.Path(__file__).parent / "fixtures" / "state.json").read_text(encoding="utf-8"))
KEY = "sbha_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8S9t0U-_"
assert len(KEY) == 48


def run(coro):
    return asyncio.run(coro)


# ---- A stand-in for SunBack's ha function ----
class FakeSunBack:
    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.answer: tuple[int, dict, dict] = (200, STATE, {})

    async def handle(self, req: web.Request) -> web.Response:
        body = await req.json()
        self.calls.append({"headers": dict(req.headers), "body": body})
        status, data, headers = self.answer
        return web.json_response(data, status=status, headers=headers)


async def with_server(fake: FakeSunBack, fn):
    app = web.Application()
    app.router.add_post("/functions/v1/ha", fake.handle)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    try:
        async with aiohttp.ClientSession() as session:
            return await fn(SunBackApi(session, KEY, f"http://127.0.0.1:{port}/functions/v1/ha"), session, port)
    finally:
        await runner.cleanup()


def test_key_format():
    assert key_ok(KEY) and key_ok("  " + KEY + "\n")
    for bad in ["", KEY[:-1], KEY + "x", "sbhb_" + KEY[5:], KEY[:-1] + "!", "eyJhbGciOiJIUzI1NiJ9.x.y", KEY[:-1] + "é"]:
        assert not key_ok(bad), bad


def test_state_sends_the_key_in_its_own_header():
    fake = FakeSunBack()

    async def go(api, session, port):
        return await api.state()
    data = run(with_server(fake, go))
    assert data["money"]["saved_to_date"] == STATE["money"]["saved_to_date"]
    h = fake.calls[0]["headers"]
    assert h["x-sunback-key"] == KEY and h["apikey"] == PUBLISHABLE_KEY and "Authorization" not in h
    assert fake.calls[0]["body"] == {"action": "state"}


@pytest.mark.parametrize("status,data,headers,err", [
    (401, {"ok": False, "reason": "key"}, {}, SunBackAuthError),
    (403, {"ok": False, "reason": "pro"}, {}, SunBackNotPro),
    (429, {"ok": False, "reason": "wait", "retry": 37}, {"Retry-After": "37"}, SunBackWait),
    (500, {"ok": False, "reason": "error"}, {}, SunBackError),
    (200, {"ok": False}, {}, SunBackError),
])
def test_refusals(status, data, headers, err):
    fake = FakeSunBack()
    fake.answer = (status, data, headers)

    async def go(api, session, port):
        with pytest.raises(err) as e:
            await api.state()
        return e.value
    e = run(with_server(fake, go))
    if err is SunBackWait:
        assert e.retry == 37


def test_unreachable():
    async def go():
        async with aiohttp.ClientSession() as session:
            with pytest.raises(SunBackError):
                await SunBackApi(session, KEY, "http://127.0.0.1:9/functions/v1/ha").state()
    run(go())


def test_control_refused_says_why():
    fake = FakeSunBack()
    fake.answer = (403, {"ok": False, "reason": "control_off", "message": "Control from Home Assistant isn’t open yet."}, {})

    async def go(api, session, port):
        with pytest.raises(SunBackRefused) as e:
            await api.control("charge", 80, "hour")
        return str(e.value)
    assert "isn’t open yet" in run(with_server(fake, go))
    assert fake.calls[0]["body"] == {"action": "control", "kind": "charge", "pct": 80, "duration": "hour"}


# ---- Sensors and statistics from what the server sends ----
def test_sensor_values_from_the_server():
    v = {d.key: d.value(STATE) for d in SENSORS}
    assert v["solar_power"] == 2.84 and v["battery_level"] == 64 and v["battery_power"] == -1.12
    assert v["grid_import"] == 0 and v["grid_export"] == 0.41 and v["house_power"] == 1.31 and v["live_age"] == 60
    assert v["pv1_power"] == 1.7 and v["pv2_power"] == 1.14 and v["battery_temperature"] == 17.4
    assert v["saved_today"] == STATE["money"]["saved_today"] and v["month_saving"] == STATE["money"]["month_saving"]
    assert v["saved_to_date"] == STATE["money"]["saved_to_date"] and v["payback"] == STATE["money"]["payback_pct"]
    assert v["left_to_pay_back"] == STATE["money"]["left_to_pay_back"]
    assert v["yesterday_saving"] == STATE["history"]["days"][-1]["saved"] and v["yesterday_solar"] == STATE["history"]["days"][-1]["solar_kwh"]
    assert STATE["history"]["days"][-1]["day"] == "2026-12-22"  # today isn't in History until it's finished
    attrs = {d.key: d.attrs(STATE) for d in SENSORS if d.attrs}
    assert attrs["saved_today"]["totals_at"] == STATE["money"]["saved_today_at"] and attrs["yesterday_saving"]["date"] == "2026-12-22"
    assert len({d.key for d in SENSORS + MONTH_SENSORS}) == len(SENSORS + MONTH_SENSORS)
    assert last_month(STATE, "2026-12-23")["month"] == "2026-11"


def test_nothing_known_is_unknown_not_zero():
    empty = {"ok": True, "live": None, "money": {"saved_today": None}, "history": {"days": [], "months": []}}
    for d in SENSORS + MONTH_SENSORS:
        if d.key in ("saved_to_date", "payback", "left_to_pay_back", "month_saving"):
            continue
        assert d.value(empty) is None, d.key
    assert last_month(empty, "2026-12-23") is None


def test_statistics_rows_run_from_the_first_day():
    rows = statistics_rows(STATE, "daily_saving")
    days = STATE["history"]["days"]
    assert len(rows) == len(days)
    assert rows[0]["start"] == datetime(2026, 12, 1, tzinfo=UK) and rows[0]["state"] == days[0]["saved"]
    assert abs(rows[-1]["sum"] - sum(d["saved"] for d in days)) < 1e-6
    m = statistics_rows(STATE, "monthly_solar")
    assert [r["start"].month for r in m] == [9, 10, 11, 12] and m[0]["state"] == STATE["history"]["months"][0]["solar_kwh"]


def test_history_key_and_poll():
    s2 = copy.deepcopy(STATE)
    assert history_key(s2) == history_key(STATE)
    s2["history"]["days"][-1]["saved"] += 0.01
    assert history_key(s2) != history_key(STATE)
    assert next_poll(STATE, POLL_SECONDS) == timedelta(seconds=65)
    assert next_poll({"poll_seconds": 10}, POLL_SECONDS) == timedelta(seconds=61)  # never under a minute
    assert next_poll(None, POLL_SECONDS) == timedelta(seconds=65)


# ---- Config flow, coordinator, services (Home Assistant, or the stand-in) ----
class FakeApi:
    def __init__(self, answer):
        self.answer = answer
        self.controls: list = []

    async def state(self):
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer

    async def control(self, kind, pct=None, duration=None):
        self.controls.append((kind, pct, duration))
        return {"ok": True, "result": "confirmed"}


def _flow(monkeypatch, answer, existing=()):
    from homeassistant.core import HomeAssistant
    from custom_components.sunback import config_flow
    monkeypatch.setattr(config_flow, "SunBackApi", lambda session, key: FakeApi(answer))
    f = config_flow.SunBackConfigFlow()
    f.hass = HomeAssistant()
    f.existing = list(existing)
    return f


def test_config_flow_adds_the_member(monkeypatch):
    r = run(_flow(monkeypatch, STATE).async_step_user({CONF_KEY: " " + KEY + " "}))
    assert r["type"] == "create_entry" and r["data"] == {CONF_KEY: KEY} and r["unique_id"] == "0a8ca5e3"


@pytest.mark.parametrize("answer,key,error", [
    (SunBackAuthError("key"), KEY, "invalid_key"),
    (SunBackNotPro("pro"), KEY, "not_pro"),
    (SunBackWait(30), KEY, "wait"),
    (SunBackError("down"), KEY, "cannot_connect"),
    (STATE, "not-a-key", "invalid_key"),
])
def test_config_flow_errors(monkeypatch, answer, key, error):
    r = run(_flow(monkeypatch, answer).async_step_user({CONF_KEY: key}))
    assert r["type"] == "form" and r["errors"] == {"base": error}


def test_config_flow_same_member_twice_updates_the_key(monkeypatch):
    from homeassistant.config_entries import AbortFlow, ConfigEntry
    old = ConfigEntry(data={CONF_KEY: "old"}, unique_id="0a8ca5e3")
    with pytest.raises(AbortFlow):
        run(_flow(monkeypatch, STATE, [old]).async_step_user({CONF_KEY: KEY}))
    assert old.data[CONF_KEY] == KEY


def test_reauth_new_key_same_member_only(monkeypatch):
    from homeassistant.config_entries import ConfigEntry
    entry = ConfigEntry(data={CONF_KEY: "old"}, unique_id="0a8ca5e3")
    f = _flow(monkeypatch, STATE)
    f.reauth_entry = entry
    assert run(f.async_step_reauth_confirm({CONF_KEY: KEY}))["reason"] == "reauth_successful" and entry.data[CONF_KEY] == KEY
    other = dict(STATE, member="12345678")
    f = _flow(monkeypatch, other)
    f.reauth_entry = ConfigEntry(data={CONF_KEY: "old"}, unique_id="0a8ca5e3")
    assert run(f.async_step_reauth_confirm({CONF_KEY: KEY}))["errors"] == {"base": "other_member"}


def test_coordinator(monkeypatch):
    from homeassistant.core import HomeAssistant
    from homeassistant.exceptions import ConfigEntryAuthFailed
    from homeassistant.helpers.update_coordinator import UpdateFailed
    from custom_components.sunback.coordinator import SunBackCoordinator
    c = SunBackCoordinator(HomeAssistant(), FakeApi(STATE))
    assert run(c._async_update_data()) == STATE and c.update_interval == timedelta(seconds=65)
    c.data = STATE
    c.api = FakeApi(SunBackWait(20))
    assert run(c._async_update_data()) is STATE  # inside the minute: the last figures stay
    c.api = FakeApi(SunBackAuthError("key"))
    with pytest.raises(ConfigEntryAuthFailed):
        run(c._async_update_data())
    for e in (SunBackNotPro("pro"), SunBackError("down")):
        c.api = FakeApi(e)
        with pytest.raises(UpdateFailed):
            run(c._async_update_data())
    assert c.history_changed() and not c.history_changed()


def test_setup_sensors_statistics_and_control_service(monkeypatch):
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant, ServiceCall
    from homeassistant.exceptions import HomeAssistantError
    import custom_components.sunback as integ
    from custom_components.sunback import sensor
    fake = FakeApi(STATE)
    monkeypatch.setattr(integ, "SunBackApi", lambda session, key: fake)
    hass, entry = HomeAssistant(), ConfigEntry(data={CONF_KEY: KEY}, unique_id="0a8ca5e3")
    assert run(integ.async_setup_entry(hass, entry))
    # Sensors
    made = []
    run(sensor.async_setup_entry(hass, entry, lambda ents: made.extend(ents)))
    by = {e._d.key: e for e in made}
    assert by["saved_today"].native_value == STATE["money"]["saved_today"] and by["solar_power"].native_value == 2.84
    assert by["payback"]._attr_unique_id == "0a8ca5e3_payback"
    # Statistics written once for the same History, again when it changes (only with the stand-in, which records them)
    if "written" in dir(__import__("homeassistant.components.recorder.statistics", fromlist=["x"])):
        from homeassistant.components.recorder.statistics import written
        assert {m.statistic_id for m, _ in written} == {"sunback:daily_saving", "sunback:daily_solar", "sunback:monthly_saving", "sunback:monthly_solar"}
        n = len(written)
        coord = hass.data["sunback"]["e1"]
        run(coord.async_refresh())
        assert len(written) == n
        changed = copy.deepcopy(STATE)
        changed["history"]["days"].append({"day": "2026-12-23", "solar_kwh": 5.0, "saved": 1.5})
        fake.answer = changed
        run(coord.async_refresh())
        assert len(written) == n + 4
    # Control: refused while SunBack says it isn't open; sent when it is
    fn, schema = hass.services.handlers[("sunback", "control")]
    call = ServiceCall(schema({"kind": "charge", "pct": 80}))
    with pytest.raises(HomeAssistantError):
        run(fn(call))
    assert fake.controls == []
    hass.data["sunback"]["e1"].data = dict(STATE, control=True)
    assert run(fn(call))["result"] == "confirmed" and fake.controls == [("charge", 80, "hour")]
    with pytest.raises(Exception):
        schema({"kind": "schedule"})  # never the schedule or extra slots from Home Assistant
    assert run(integ.async_unload_entry(hass, entry)) and not hass.services.has_service("sunback", "control")


def test_strings_cover_every_error():
    strings = json.loads((pathlib.Path(sb_api.__file__).parent / "strings.json").read_text(encoding="utf-8"))
    errs = set(strings["config"]["error"])
    assert {"invalid_key", "not_pro", "wait", "cannot_connect", "other_member"} <= errs
    assert json.loads((pathlib.Path(sb_api.__file__).parent / "translations" / "en.json").read_text(encoding="utf-8")) == strings
