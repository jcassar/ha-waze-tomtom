"""Diagnostics: the settings and the latest reading, without the key, the name, the places or the street filters
(they point at home and work).

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_KEY, CONF_NAME
from homeassistant.core import HomeAssistant

from .const import CONF_BASE_COORDINATES, CONF_DESTINATION, CONF_EXCL_FILTER, CONF_INCL_FILTER, CONF_ORIGIN
from .coordinator import TomTomConfigEntry

TO_REDACT = {
    CONF_API_KEY,
    CONF_BASE_COORDINATES,
    CONF_DESTINATION,
    CONF_EXCL_FILTER,
    CONF_INCL_FILTER,
    CONF_NAME,
    CONF_ORIGIN,
    "title",
    "route",
    "street_names",
}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: TomTomConfigEntry) -> dict[str, Any]:
    """The diagnostics of one route."""
    coordinator = entry.runtime_data
    data = coordinator.data
    return {
        "data": async_redact_data(dict(entry.data), TO_REDACT),
        "options": async_redact_data(dict(entry.options), TO_REDACT),
        "update_interval_minutes": coordinator.update_interval.total_seconds() / 60
        if coordinator.update_interval
        else None,
        "last_update_success": coordinator.last_update_success,
        "coordinator_data": None if data is None else async_redact_data(asdict(data), TO_REDACT),
    }
