"""Taking over a Waze Travel Time route: its sensor's entity ID (so its history and statistics go on), name, icon,
area, labels and aliases; then the Waze entry is deleted.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import CONF_MIGRATE_FROM, DOMAIN, LOGGER, WAZE_DOMAIN


@dataclass
class Takeover:
    """What the new sensor takes from the Waze one, applied once the sensor exists: Home Assistant names a new
    sensor after its device and area, whatever the registry was given before."""

    hass: HomeAssistant
    entry: ConfigEntry
    old: er.RegistryEntry

    def apply(self) -> None:
        """Gives the new sensor the Waze sensor's entity ID and customisations."""
        registry = er.async_get(self.hass)
        entity_id = registry.async_get_entity_id(Platform.SENSOR, DOMAIN, self.entry.entry_id)
        if entity_id is None:
            return
        old = self.old
        changes: dict = {
            "name": old.name,
            "icon": old.icon,
            "area_id": old.area_id,
            "labels": set(old.labels),
            "aliases": set(old.aliases),
        }
        if entity_id != old.entity_id and registry.async_get(old.entity_id) is None:
            changes["new_entity_id"] = old.entity_id
        registry.async_update_entity(entity_id, **changes)
        LOGGER.info("%s took over %s from Waze Travel Time", self.entry.title, old.entity_id)


async def async_take_over_waze(hass: HomeAssistant, entry: ConfigEntry) -> Takeover | None:
    """Once, on the first setup of a route copied from Waze with "Replace the Waze route" on: deletes the Waze entry
    (which frees its sensor's entity ID) and returns what to apply once the new sensor exists."""
    waze_id = entry.data[CONF_MIGRATE_FROM]
    registry = er.async_get(hass)
    old = next(
        (
            item
            for item in er.async_entries_for_config_entry(registry, waze_id)
            if item.domain == Platform.SENSOR and item.platform == WAZE_DOMAIN
        ),
        None,
    )
    waze_entry = hass.config_entries.async_get_entry(waze_id)
    if waze_entry is not None and waze_entry.domain == WAZE_DOMAIN:
        await hass.config_entries.async_remove(waze_id)
    elif old is not None:
        registry.async_remove(old.entity_id)
    hass.config_entries.async_update_entry(
        entry, data={key: value for key, value in entry.data.items() if key != CONF_MIGRATE_FROM}
    )
    return Takeover(hass, entry, old) if old is not None else None
