"""The coordinator: one route, read every five minutes (longer when many routes share one key's monthly requests).

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from math import ceil, floor

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_API_KEY, CONF_REGION
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.issue_registry import IssueSeverity, async_create_issue, async_delete_issue
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util.hass_dict import HassKey

from .api import TomTomAuthError, TomTomClient, TomTomConnectionError, TomTomError
from .const import (
    CONF_AVOID_FERRIES,
    CONF_AVOID_SUBSCRIPTION_ROADS,
    CONF_AVOID_TOLL_ROADS,
    CONF_BASE_COORDINATES,
    CONF_MONTHLY_QUOTA,
    CONF_DESTINATION,
    CONF_EXCL_FILTER,
    CONF_INCL_FILTER,
    CONF_ORIGIN,
    CONF_REALTIME,
    CONF_TIME_DELTA,
    CONF_UNITS,
    CONF_VEHICLE_TYPE,
    DEFAULT_MONTHLY_QUOTA,
    DEFAULT_REGION,
    DOMAIN,
    LOGGER,
    METRIC_UNITS,
    MIN_UPDATE_INTERVAL_MINUTES,
    QUOTA_DAYS,
    QUOTA_RESERVE,
    SECONDS_BETWEEN_API_CALLS,
)
from .travel import (
    TravelTimeError,
    async_get_travel_times,
    async_resolve_place,
    base_coordinates_to_tuple,
    time_delta_minutes,
)

type TomTomConfigEntry = ConfigEntry[TomTomTravelTimeCoordinator]

SEMAPHORE: HassKey[asyncio.Semaphore] = HassKey(f"{DOMAIN}_semaphore")
POLLING: HassKey[set[TomTomTravelTimeCoordinator]] = HassKey(f"{DOMAIN}_polling")


@dataclass
class TomTomTravelTimeData:
    """The best route that passes the filters (Waze's attributes, then TomTom's extras)."""

    origin: str
    destination: str
    duration: float | None
    distance: float | None
    route: str | None
    traffic_delay: float | None = None
    duration_without_traffic: float | None = None
    departure_time: str | None = None
    arrival_time: str | None = None
    street_names: list[str] | None = None
    routes_found: int = 0


def polling_interval(routes: int, monthly_quota: int) -> timedelta:
    """How often each of `routes` routes sharing one key may be read: the key's routing requests a month less a 10%
    reserve for the action and refreshes, spread over a 31-day month; every five minutes at most."""
    budget = monthly_quota * (1 - QUOTA_RESERVE)
    if routes < 1 or budget <= 0:
        return timedelta(minutes=MIN_UPDATE_INTERVAL_MINUTES)
    minutes = ceil(24 * 60 * QUOTA_DAYS * routes / budget)
    return timedelta(minutes=max(MIN_UPDATE_INTERVAL_MINUTES, minutes))


class TomTomTravelTimeCoordinator(DataUpdateCoordinator[TomTomTravelTimeData]):
    """Reads one route."""

    config_entry: TomTomConfigEntry

    def __init__(self, hass: HomeAssistant, entry: TomTomConfigEntry, client: TomTomClient) -> None:
        super().__init__(
            hass,
            LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(minutes=MIN_UPDATE_INTERVAL_MINUTES),
        )
        self.client = client
        hass.data.setdefault(SEMAPHORE, asyncio.Semaphore(1))

    @property
    def api_key(self) -> str:
        """The key this route is read with: routes with the same key share its monthly requests."""
        return str(self.config_entry.data[CONF_API_KEY]).strip()

    @property
    def monthly_quota(self) -> int:
        """The key's routing requests a month (TomTom's free plan: about 20,000)."""
        return int(self.config_entry.options.get(CONF_MONTHLY_QUOTA) or DEFAULT_MONTHLY_QUOTA)

    @callback
    def async_add_listener(self, update_callback: CALLBACK_TYPE, context: object = None) -> Callable[[], None]:
        """Counts this route among the ones polling once an entity listens."""
        remove = super().async_add_listener(update_callback, context)
        if not self.config_entry.pref_disable_polling:
            polling = self.hass.data.setdefault(POLLING, set())
            if self not in polling:
                polling.add(self)
                self._async_update_intervals()
        return remove

    @callback
    def _unschedule_refresh(self) -> None:
        super()._unschedule_refresh()
        self._async_remove_polling()

    async def async_shutdown(self) -> None:
        """Stops counting this route when its entry is unloaded."""
        await super().async_shutdown()
        self._async_remove_polling()

    @callback
    def _async_remove_polling(self) -> None:
        if (polling := self.hass.data.get(POLLING)) and self in polling:
            polling.discard(self)
            self._async_update_intervals(removed_key=self.api_key)

    @callback
    def _async_update_intervals(self, removed_key: str | None = None) -> None:
        """Spreads each key's monthly requests over the routes polling with it, and warns when a key carries more
        routes than it can read once an hour."""
        polling = self.hass.data.get(POLLING, set())
        keys = {coordinator.api_key for coordinator in polling}
        crowded = False
        for key in keys:
            group = [coordinator for coordinator in polling if coordinator.api_key == key]
            quota = min(coordinator.monthly_quota for coordinator in group)
            interval = polling_interval(len(group), quota)
            if len(group) > floor(quota * (1 - QUOTA_RESERVE) / (24 * QUOTA_DAYS)):
                crowded = True
            for coordinator in group:
                if coordinator.update_interval != interval:
                    coordinator.update_interval = interval
                    if coordinator._unsub_refresh is not None:  # noqa: SLF001 - reschedule only when it is running
                        coordinator._schedule_refresh()  # noqa: SLF001
        if crowded:
            async_create_issue(
                self.hass,
                DOMAIN,
                "too_many_polling_routes",
                is_fixable=False,
                severity=IssueSeverity.WARNING,
                translation_key="too_many_polling_routes",
                learn_more_url="https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/entities.md#how-often",
            )
        else:
            async_delete_issue(self.hass, DOMAIN, "too_many_polling_routes")

    async def _async_update_data(self) -> TomTomTravelTimeData:
        """Reads the route with the options as they are now."""
        entry = self.config_entry
        options = entry.options
        region = str(entry.data.get(CONF_REGION) or DEFAULT_REGION)
        base = base_coordinates_to_tuple(options.get(CONF_BASE_COORDINATES))
        LOGGER.debug("Fetching route for %s", entry.title)
        async with self.hass.data[SEMAPHORE]:
            try:
                origin = await async_resolve_place(
                    self.hass, self.client, entry.data[CONF_ORIGIN], region=region, base_coordinates=base
                )
                destination = await async_resolve_place(
                    self.hass, self.client, entry.data[CONF_DESTINATION], region=region, base_coordinates=base
                )
                routes = await async_get_travel_times(
                    self.client,
                    origin.coordinates,
                    destination.coordinates,
                    vehicle_type=options.get(CONF_VEHICLE_TYPE, "car"),
                    avoid_toll_roads=bool(options.get(CONF_AVOID_TOLL_ROADS)),
                    avoid_subscription_roads=bool(options.get(CONF_AVOID_SUBSCRIPTION_ROADS)),
                    avoid_ferries=bool(options.get(CONF_AVOID_FERRIES)),
                    realtime=bool(options.get(CONF_REALTIME, True)),
                    units=options.get(CONF_UNITS, METRIC_UNITS),
                    incl_filters=options.get(CONF_INCL_FILTER),
                    excl_filters=options.get(CONF_EXCL_FILTER),
                    time_delta=time_delta_minutes(options.get(CONF_TIME_DELTA)),
                )
            except TomTomAuthError as err:
                raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="auth_failed") from err
            except TravelTimeError as err:
                raise UpdateFailed(
                    translation_domain=DOMAIN,
                    translation_key=err.translation_key,
                    translation_placeholders=err.translation_placeholders,
                ) from err
            except TomTomConnectionError as err:
                raise UpdateFailed(
                    translation_domain=DOMAIN,
                    translation_key="connection_error",
                    translation_placeholders={"error": str(err)},
                ) from err
            except TomTomError as err:
                raise UpdateFailed(
                    translation_domain=DOMAIN,
                    translation_key="update_error",
                    translation_placeholders={"error": str(err)},
                ) from err
            finally:
                await asyncio.sleep(SECONDS_BETWEEN_API_CALLS)
        if not routes:
            return TomTomTravelTimeData(origin.text, destination.text, None, None, None)
        best = routes[0]
        return TomTomTravelTimeData(
            origin=origin.text,
            destination=destination.text,
            duration=best.duration,
            distance=best.distance,
            route=best.name,
            traffic_delay=best.traffic_delay,
            duration_without_traffic=best.no_traffic_duration,
            departure_time=best.departure_time,
            arrival_time=best.arrival_time,
            street_names=best.street_names,
            routes_found=len(routes),
        )
