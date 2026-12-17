"""Taking over a Waze Travel Time route: its sensor's entity ID (so its history and statistics go on), name, icon,
area, labels and aliases; then the Waze entry is deleted.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import CONF_MIGRATE_FROM, DOMAIN, LOGGER, WAZE_DOMAIN


async def async_take_over_waze(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Once, on the first setup of a route copied from Waze with "Replace the Waze route" on."""
    waze_id = entry.data[CONF_MIGRATE_FROM]
    registry = er.async_get(hass)
    waze_entry = hass.config_entries.async_get_entry(waze_id)
    old = next(
        (
            item
            for item in er.async_entries_for_config_entry(registry, waze_id)
            if item.domain == Platform.SENSOR and item.platform == WAZE_DOMAIN
        ),
        None,
    )
    if waze_entry is not None and waze_entry.domain == WAZE_DOMAIN:
        await hass.config_entries.async_remove(waze_id)  # unloads it and frees its entity ID
    elif old is not None:
        registry.async_remove(old.entity_id)
    if old is not None:
        new = registry.async_get_or_create(
            Platform.SENSOR,
            DOMAIN,
            entry.entry_id,
            config_entry=entry,
            suggested_object_id=old.entity_id.split(".", 1)[1],
        )
        changes: dict = {
            "name": old.name,
            "icon": old.icon,
            "area_id": old.area_id,
            "labels": set(old.labels),
            "aliases": set(old.aliases),
        }
        if new.entity_id != old.entity_id and registry.async_get(old.entity_id) is None:
            changes["new_entity_id"] = old.entity_id
        registry.async_update_entity(new.entity_id, **changes)
        LOGGER.info("%s took over %s from Waze Travel Time", entry.title, old.entity_id)
    hass.config_entries.async_update_entry(
        entry, data={key: value for key, value in entry.data.items() if key != CONF_MIGRATE_FROM}
    )
