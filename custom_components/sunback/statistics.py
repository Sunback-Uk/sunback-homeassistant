"""History's daily and monthly totals into Home Assistant's statistics, for its graphs (written when they change)."""
from __future__ import annotations

from typing import Any

from homeassistant.components.recorder.models import StatisticData, StatisticMetaData
from homeassistant.components.recorder.statistics import async_add_external_statistics
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .data import STATS, statistics_rows


def write_history(hass: HomeAssistant, state: dict[str, Any]) -> None:
    for stat, (name, unit, _part, _field) in STATS.items():
        rows = statistics_rows(state, stat)
        if not rows:
            continue
        meta = StatisticMetaData(has_mean=False, has_sum=True, name=name, source=DOMAIN, statistic_id=f"{DOMAIN}:{stat}", unit_of_measurement=unit)
        async_add_external_statistics(hass, meta, [StatisticData(start=r["start"], state=r["state"], sum=r["sum"]) for r in rows])
