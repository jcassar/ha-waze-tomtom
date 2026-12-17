"""The travel time sensor: minutes, with Waze's attributes (duration, distance, route, origin, destination) and
TomTom's extras.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import CONF_NAME, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, CONFIGURATION_URL, DEFAULT_NAME, DOMAIN
from .coordinator import TomTomConfigEntry, TomTomTravelTimeCoordinator

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: TomTomConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """One sensor per route."""
    async_add_entities([TomTomTravelTimeSensor(entry.entry_id, entry.data.get(CONF_NAME, DEFAULT_NAME), entry.runtime_data)])


class TomTomTravelTimeSensor(CoordinatorEntity[TomTomTravelTimeCoordinator], SensorEntity):
    """The travel time of one route, in minutes."""

    _attr_attribution = ATTRIBUTION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_suggested_display_precision = 0
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_translation_key = "travel_time"
    _attr_device_info = DeviceInfo(
        entry_type=DeviceEntryType.SERVICE,
        name="TomTom",
        manufacturer="TomTom",
        identifiers={(DOMAIN, DOMAIN)},
        configuration_url=CONFIGURATION_URL,
    )
    # The street list changes with the route: keep it out of the history database.
    _unrecorded_attributes = frozenset({"street_names"})

    def __init__(self, unique_id: str, name: str, coordinator: TomTomTravelTimeCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = unique_id
        self._attr_name = name

    @property
    def native_value(self) -> float | None:
        """Minutes, as the route is driven now (or at the chosen departure)."""
        return self.coordinator.data.duration if self.coordinator.data is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Waze's attributes, in Waze's order, then TomTom's."""
        data = self.coordinator.data
        if data is None:
            return None
        return {
            "duration": data.duration,
            "distance": data.distance,
            "route": data.route,
            "origin": data.origin,
            "destination": data.destination,
            "traffic_delay": data.traffic_delay,
            "duration_without_traffic": data.duration_without_traffic,
            "departure_time": data.departure_time,
            "arrival_time": data.arrival_time,
            "routes_found": data.routes_found,
            "street_names": data.street_names or [],
        }
