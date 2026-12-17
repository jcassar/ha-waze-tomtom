"""Waze-compatible Travel Time (TomTom): Waze Travel Time's sensors and action, on TomTom's official Routing API.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from homeassistant.const import CONF_API_KEY, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import TomTomClient
from .const import CONF_MIGRATE_FROM, CONF_REFERER, DOMAIN
from .coordinator import TomTomConfigEntry, TomTomTravelTimeCoordinator
from .migrate import async_take_over_waze
from .services import async_setup_services

PLATFORMS: list[Platform] = [Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Registers the get_travel_times action."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: TomTomConfigEntry) -> bool:
    """Takes over the Waze route it replaces (first setup only), reads the route once, then sets up its sensor."""
    takeover = await async_take_over_waze(hass, entry) if entry.data.get(CONF_MIGRATE_FROM) else None
    client = TomTomClient(async_get_clientsession(hass), entry.data[CONF_API_KEY], entry.data.get(CONF_REFERER))
    coordinator = TomTomTravelTimeCoordinator(hass, entry, client)
    entry.runtime_data = coordinator
    await coordinator.async_config_entry_first_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    if takeover is not None:
        takeover.apply()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TomTomConfigEntry) -> bool:
    """Removes the route's sensor."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
