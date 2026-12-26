"""What SunBack's figures become in Home Assistant: the sensors, and History's totals as statistics.

Plain Python (no Home Assistant imports), so it's tested on its own. Device and state classes are Home Assistant's
own names for them.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Callable
from zoneinfo import ZoneInfo

UK = ZoneInfo("Europe/London")


def _get(state: dict[str, Any] | None, *path: str) -> Any:
    x: Any = state
    for p in path:
        if not isinstance(x, dict):
            return None
        x = x.get(p)
    return x


def _last(state: dict[str, Any] | None, part: str, field: str) -> Any:
    rows = _get(state, "history", part) or []
    return rows[-1].get(field) if rows else None


@dataclass(frozen=True)
class Sensor:
    key: str
    name: str
    unit: str | None
    device_class: str | None
    state_class: str | None
    value: Callable[[dict[str, Any] | None], Any]
    # sunback:<name> from frontend/sunback-icons.js (the app's own drawings), or one worked out from the figures
    icon: str | Callable[[dict[str, Any] | None], str] | None = None
    attrs: Callable[[dict[str, Any] | None], dict[str, Any]] | None = None


def _history_attrs(part: str) -> Callable[[dict[str, Any] | None], dict[str, Any]]:
    def f(state: dict[str, Any] | None) -> dict[str, Any]:
        rows = _get(state, "history", part) or []
        last = rows[-1] if rows else {}
        return {"date" if part == "days" else "month": last.get("day") or last.get("month")}
    return f


def _sun(*path: str) -> Callable[[dict[str, Any] | None], str]:
    """The sun, or the moon while there's no solar (as Live's power flow)."""
    return lambda s: "sunback:night" if _get(s, *path) == 0 else "sunback:solar"


def _battery(state: dict[str, Any] | None) -> str:
    """Charging (below 0), powering the home (above 0), or still: the icons on Control's tiles."""
    kw = _get(state, "live", "battery_kw")
    if kw is None:
        return "sunback:battery"
    return "sunback:charge" if kw < 0 else "sunback:battery-use" if kw > 0 else "sunback:pause"


SENSORS: tuple[Sensor, ...] = (
    # Live
    Sensor("solar_power", "Solar", "kW", "power", "measurement", lambda s: _get(s, "live", "solar_kw"), _sun("live", "solar_kw")),
    Sensor("battery_level", "Battery", "%", "battery", "measurement", lambda s: _get(s, "live", "battery_pct"), "sunback:battery"),
    # Below 0 is charging, above 0 is powering the home
    Sensor("battery_power", "Battery power", "kW", "power", "measurement", lambda s: _get(s, "live", "battery_kw"), _battery),
    Sensor("grid_import", "Grid import", "kW", "power", "measurement", lambda s: _get(s, "live", "grid_import_kw"), "sunback:grid"),
    Sensor("grid_export", "Grid export", "kW", "power", "measurement", lambda s: _get(s, "live", "grid_export_kw"), "sunback:grid"),
    Sensor("house_power", "House use", "kW", "power", "measurement", lambda s: _get(s, "live", "house_kw"), "sunback:home"),
    # Each string (systems with two); 0 at night. Battery temperature: Sunsynk and GivEnergy (Fox doesn't report it);
    # Home Assistant's thermometer, as SunBack has no drawing of its own for it
    Sensor("pv1_power", "PV1", "kW", "power", "measurement", lambda s: _get(s, "live", "pv1_kw"), _sun("live", "pv1_kw")),
    Sensor("pv2_power", "PV2", "kW", "power", "measurement", lambda s: _get(s, "live", "pv2_kw"), _sun("live", "pv2_kw")),
    Sensor("battery_temperature", "Battery temperature", "°C", "temperature", "measurement", lambda s: _get(s, "live", "battery_temp_c")),
    Sensor("live_age", "Live figures age", "s", "duration", "measurement", lambda s: _get(s, "live", "age"), "sunback:flow",
           lambda s: {"read_at": _get(s, "live", "at"), "no_new_data": _get(s, "live", "quiet"), "note": _get(s, "note")}),
    Sensor("solar_today", "Solar today", "kWh", "energy", "total_increasing", lambda s: _get(s, "live", "today", "solar_kwh"), "sunback:solar",
           lambda s: {"totals_at": _get(s, "live", "today", "at")}),
    # Money
    Sensor("saved_today", "Saved today", "GBP", "monetary", "total", lambda s: _get(s, "money", "saved_today"), "sunback:payback",
           lambda s: {"totals_at": _get(s, "money", "saved_today_at")}),
    Sensor("month_saving", "This month’s saving", "GBP", "monetary", "total", lambda s: _get(s, "money", "month_saving"), "sunback:payback"),
    Sensor("saved_to_date", "Saved to date", "GBP", "monetary", "total", lambda s: _get(s, "money", "saved_to_date"), "sunback:payback"),
    Sensor("payback", "Payback", "%", None, "measurement", lambda s: _get(s, "money", "payback_pct"), "sunback:payback"),
    Sensor("left_to_pay_back", "Left to pay back", "GBP", "monetary", "total", lambda s: _get(s, "money", "left_to_pay_back"), "sunback:payback"),
    # History: the last whole day and month (all of them go into statistics)
    Sensor("yesterday_saving", "Yesterday’s saving", "GBP", "monetary", None, lambda s: _last(s, "days", "saved"), "sunback:history", _history_attrs("days")),
    Sensor("yesterday_solar", "Yesterday’s solar", "kWh", "energy", None, lambda s: _last(s, "days", "solar_kwh"), "sunback:solar", _history_attrs("days")),
)


# ---- Control from Home Assistant (26-Dec-2026): what's running, and what a change did ----
def _hm(iso: str | None) -> str | None:
    """An ISO time as HH:MM in the UK."""
    try:
        return datetime.fromisoformat(str(iso).replace("Z", "+00:00")).astimezone(UK).strftime("%H:%M") if iso else None
    except ValueError:
        return None


def _until(ends_at: str | None) -> str:
    hm = _hm(ends_at)
    return f"until {hm}" if hm else "until you put it back"


def control_text(state: dict[str, Any] | None) -> str | None:
    """The Control sensor: the change SunBack has running, as Control's screen says it. Unknown (None) while Control
    isn't open, or when SunBack didn't say."""
    if not _get(state, "control") or "control_active" not in (state or {}):
        return None
    a = state["control_active"]
    if not a:
        return "Nothing running"
    kind, pct, until = a.get("kind"), a.get("pct"), _until(a.get("ends_at"))
    if kind == "charge":
        text = f"Charging to {pct}% {until}" if pct is not None else f"Charging from the grid {until}"
    elif kind == "use":
        text = f"Using battery to {pct}% {until}" if pct is not None else f"Using battery {until}"
    elif kind == "pause":
        text = f"Paused {until}"
    elif kind == "extra":
        text = f"Cheap-rate slot {until}"
    elif kind == "schedule":
        text = "Schedule changed until midnight"
    else:
        text = f"Change running {until}"
    return text if a.get("result") == "confirmed" else text + " (not confirmed)"


def _control_icon(state: dict[str, Any] | None) -> str:
    kind = (_get(state, "control_active") or {}).get("kind") if _get(state, "control") else None
    return {"charge": "sunback:charge", "use": "sunback:battery-use", "pause": "sunback:pause"}.get(kind, "sunback:control")


def _control_attrs(state: dict[str, Any] | None) -> dict[str, Any]:
    a = _get(state, "control_active") or {}
    # The inverter's time slot running now (HH:MM, UK time): Duration "slot" ends at slot_end
    slot = _get(state, "control_slot") or {}
    # Every time slot, as SunBack's Schedule view shows them, and when those settings were read
    sched = _get(state, "control_schedule") or {}
    return {"kind": a.get("kind"), "battery_level": a.get("pct"), "ends_at": a.get("ends_at"), "confirmed": a.get("result") == "confirmed" if a else None,
            "slot_start": slot.get("start"), "slot_end": slot.get("end"), "schedule": sched.get("slots") or [], "schedule_at": sched.get("at")}


CONTROL_SENSOR = Sensor("control", "Control", None, None, None, control_text, _control_icon, _control_attrs)

# ---- Octopus's extra slots (26-Dec-2026): Intelligent Go members with Octopus connected ----
def _extra(state: dict[str, Any] | None, now: datetime | None = None) -> tuple[dict[str, Any] | None, bool]:
    """The extra slot running now, else the next one: (slot, running now)."""
    now = now or datetime.now(UK)
    for s in (_get(state, "octopus_extra", "slots") or []):
        try:
            start, end = (datetime.fromisoformat(str(s[k]).replace("Z", "+00:00")) for k in ("start", "end"))
        except (KeyError, ValueError):
            continue
        if end > now:
            return s, start <= now
    return None, False


def extra_text(state: dict[str, Any] | None, now: datetime | None = None) -> str | None:
    """The Octopus extra slot sensor: "Now until 15:30", "Today 14:00–15:30", "Tomorrow 01:00–02:00" or "None planned".
    Unknown (None) when SunBack didn't say. Never "cheap": Octopus's bill says whether it was."""
    if not _get(state, "octopus_extra"):
        return None
    now = now or datetime.now(UK)
    s, running = _extra(state, now)
    if not s:
        return "None planned"
    if running:
        return f"Now until {_hm(s['end'])}"
    day = datetime.fromisoformat(str(s["start"]).replace("Z", "+00:00")).astimezone(UK).date()
    when = "Today" if day == now.astimezone(UK).date() else "Tomorrow" if day == now.astimezone(UK).date() + timedelta(days=1) else day.strftime("%d-%b")
    return f"{when} {_hm(s['start'])}–{_hm(s['end'])}"


def _extra_attrs(state: dict[str, Any] | None) -> dict[str, Any]:
    s, running = _extra(state)
    return {"starts_at": (s or {}).get("start"), "ends_at": (s or {}).get("end"), "active": running,
            "slots": [{"start": x.get("start"), "end": x.get("end")} for x in (_get(state, "octopus_extra", "slots") or [])],
            "checked_at": _get(state, "octopus_extra", "checked_at")}


EXTRA_SENSOR = Sensor("octopus_extra", "Octopus extra slot", None, None, None, extra_text, "sunback:grid", _extra_attrs)

_DONE = {"charge": "charging from the grid", "use": "using your battery", "pause": "battery paused"}
_DIDNT = {"charge": "charge your battery", "use": "use your battery", "pause": "pause your battery", "put_back": "put your settings back", "end": "put your settings back"}
_SENT = {"charge": "charge", "use": "use battery", "pause": "pause"}


def control_note(kind: str, pct: int | None, reply: dict[str, Any] | None, error: str | None = None) -> tuple[str, str]:
    """The notification after a Control change from Home Assistant: (title, message). reply: SunBack's answer to the
    change; error: why it didn't happen (SunBack's own words where it gave them)."""
    if error is not None:
        return "SunBack didn’t " + _DIDNT.get(kind, "make the change"), error
    result = (reply or {}).get("result")
    confirmed = result == "confirmed"
    if kind in ("put_back", "end"):
        if result == "nothing":
            return "SunBack: nothing to put back", "SunBack had no change running, so your settings are as they were."
        if confirmed:
            return "SunBack: settings put back", "Your original inverter settings are back."
        return "SunBack: put back sent", "Sunsynk hasn’t shown it yet. Check Control in the SunBack app."
    if not confirmed:
        return "SunBack: " + _SENT.get(kind, "change") + " sent", "Sunsynk hasn’t shown the change yet. Check Control in the SunBack app."
    hm = _hm((reply or {}).get("ends_at"))
    then = f"until {hm}. SunBack puts your settings back then." if hm else "until you put it back."
    if kind == "charge":
        what = f"Charging to {pct}% " if pct is not None else "Charging from the grid "
    elif kind == "use":
        what = f"Using your battery down to {pct}% " if pct is not None else "Using your battery "
    elif kind == "pause":
        what = "Your battery is paused "
    else:
        what = "Changed "
    return "SunBack: " + _DONE.get(kind, "change made"), what + then


def control_after(kind: str, pct: int | None, reply: dict[str, Any]) -> tuple[bool, dict[str, Any] | None]:
    """What the Control sensor shows straight after a change, until SunBack's next reading: (known, running change).
    A put back Sunsynk hasn't shown yet leaves the sensor as it was (known False)."""
    result = reply.get("result")
    if kind in ("put_back", "end"):
        return (result in ("confirmed", "nothing"), None)
    if result in ("sent", "confirmed", "unknown"):
        return (True, {"kind": kind, "ends_at": reply.get("ends_at"), "result": result, "pct": pct if kind != "pause" else None})
    return (False, None)


def last_month(state: dict[str, Any] | None, today: str) -> dict[str, Any] | None:
    """Last month's totals (the month before today's)."""
    rows = [m for m in (_get(state, "history", "months") or []) if m.get("month", "") < today[:7]]
    return rows[-1] if rows else None


MONTH_SENSORS: tuple[Sensor, ...] = (
    Sensor("last_month_saving", "Last month’s saving", "GBP", "monetary", None, lambda s: (last_month(s, _today()) or {}).get("saved"), "sunback:history"),
    Sensor("last_month_solar", "Last month’s solar", "kWh", "energy", None, lambda s: (last_month(s, _today()) or {}).get("solar_kwh"), "sunback:solar"),
)


def _today() -> str:
    return datetime.now(UK).date().isoformat()


# History's totals for Home Assistant's statistics (graphs): one row an hour-aligned start per day or month, with a
# running sum, as Home Assistant's external statistics need. statistic_id -> (name, unit, rows)
STATS = {
    "daily_saving": ("SunBack daily saving", "GBP", "days", "saved"),
    "daily_solar": ("SunBack daily solar", "kWh", "days", "solar_kwh"),
    "monthly_saving": ("SunBack monthly saving", "GBP", "months", "saved"),
    "monthly_solar": ("SunBack monthly solar", "kWh", "months", "solar_kwh"),
}


def statistics_rows(state: dict[str, Any] | None, stat: str) -> list[dict[str, Any]]:
    """[{start (UK midnight, as a datetime), state, sum}] for one of STATS, oldest first; sum runs from the first row."""
    _, _, part, field = STATS[stat]
    out: list[dict[str, Any]] = []
    total = 0.0
    for r in _get(state, "history", part) or []:
        v = r.get(field)
        if v is None:
            continue
        when = r.get("day") or (r.get("month", "") + "-01")
        try:
            start = datetime.fromisoformat(when).replace(tzinfo=UK)
        except ValueError:
            continue
        total = round(total + float(v), 4)
        out.append({"start": start, "state": float(v), "sum": total})
    return out


def history_key(state: dict[str, Any] | None) -> str:
    """Changes when History's totals change, so statistics are only written again then."""
    days = _get(state, "history", "days") or []
    months = _get(state, "history", "months") or []
    return repr([(d.get("day"), d.get("saved"), d.get("solar_kwh")) for d in days] + [(m.get("month"), m.get("saved"), m.get("solar_kwh")) for m in months])


def next_poll(state: dict[str, Any] | None, default: int) -> timedelta:
    """How long until the next call: what SunBack asks for, never under a minute."""
    s = _get(state, "poll_seconds")
    return timedelta(seconds=max(61, int(s) if isinstance(s, (int, float)) else default))
