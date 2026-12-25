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
