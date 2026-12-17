"""Travel times as Waze gave them: places resolved like Waze (address, coordinates, entity, zone), the route
alternatives filtered on street names, distances in the chosen units.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, replace
from datetime import timedelta
import time
from typing import Any

from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, UnitOfLength
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.location import find_coordinates
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey
from homeassistant.util.unit_conversion import DistanceConverter

from .api import Route, TomTomAuthError, TomTomClient, TomTomError, TomTomNotFoundError, TomTomQuotaError, parse_coordinates
from .const import (
    ALTERNATIVES,
    DOMAIN,
    IMPERIAL_UNITS,
    LOGGER,
    REGION_BASE_COORDS,
    REGION_COUNTRIES,
    VIGNETTE_COUNTRIES,
)

GEOCODE_CACHE: HassKey[dict[tuple[str, str | None, str | None], tuple[float, float, float]]] = HassKey(
    f"{DOMAIN}_geocode"
)
GEOCODE_TTL = 24 * 3600  # an address does not move: look it up once a day, not at every update


class TravelTimeError(HomeAssistantError):
    """A travel time could not be read; the translation key says why."""


@dataclass(frozen=True)
class Place:
    """A resolved origin or destination: what Waze shows in its attributes ("lat,lon") and the coordinates."""

    text: str
    coordinates: tuple[float, float]


def base_coordinates_to_tuple(value: dict[str, float] | None) -> tuple[float, float] | None:
    """(lat, lon) from a location selector's value."""
    if not value or CONF_LATITUDE not in value or CONF_LONGITUDE not in value:
        return None
    return float(value[CONF_LATITUDE]), float(value[CONF_LONGITUDE])


def clean_filter(values: Collection[str] | str | None) -> list[str]:
    """A street filter without its empty names (Waze stores [""] for none)."""
    if values is None:
        return []
    if isinstance(values, str):
        values = [values]
    return [value.strip() for value in values if isinstance(value, str) and value.strip()]


def time_delta_minutes(value: dict[str, Any] | int | float | None) -> int:
    """Minutes from a duration selector's value ({"hours": 1, "minutes": -5}) or a number of minutes."""
    if value is None:
        return 0
    if isinstance(value, int | float):
        return int(value)
    return int(timedelta(**value).total_seconds() / 60)


async def async_resolve_place(
    hass: HomeAssistant,
    client: TomTomClient,
    value: str,
    *,
    region: str,
    base_coordinates: tuple[float, float] | None,
) -> Place:
    """Coordinates of an origin or destination, as Waze takes them: "lat,lon", an entity (person, device tracker,
    zone, sensor with a location in its state or attributes), a zone's name, or an address searched with TomTom."""
    resolved = find_coordinates(hass, value)
    if resolved is None:
        raise TravelTimeError(translation_domain=DOMAIN, translation_key="unknown_origin_or_destination")
    if coordinates := parse_coordinates(resolved):
        return Place(f"{coordinates[0]},{coordinates[1]}", coordinates)
    # The search's bias point: the base coordinates, else Home Assistant's home, else the region's (Waze's default,
    # New York for the US, would pick a namesake on the other side of the country).
    home = (hass.config.latitude, hass.config.longitude) if hass.config.latitude or hass.config.longitude else None
    bias = base_coordinates or home or REGION_BASE_COORDS.get(region.lower())
    countries = REGION_COUNTRIES.get(region.lower())
    cache = hass.data.setdefault(GEOCODE_CACHE, {})
    key = (resolved.strip().lower(), f"{bias[0]:.3f},{bias[1]:.3f}" if bias else None, countries)
    cached = cache.get(key)
    if cached and time.monotonic() - cached[2] < GEOCODE_TTL:
        coordinates = (cached[0], cached[1])
    else:
        try:
            coordinates = await client.async_geocode(resolved, bias=bias, countries=countries)
        except TomTomNotFoundError as err:
            raise TravelTimeError(translation_domain=DOMAIN, translation_key="unknown_origin_or_destination") from err
        cache[key] = (coordinates[0], coordinates[1], time.monotonic())
    return Place(f"{coordinates[0]},{coordinates[1]}", coordinates)


def filter_routes(
    routes: list[Route], incl_filters: Collection[str] | None, excl_filters: Collection[str] | None
) -> list[Route]:
    """Waze's street filters: a route is kept when one of its streets is an included one (any route when there are
    none), and dropped when one of its streets is an excluded one. Exact names."""
    incl = clean_filter(incl_filters)
    excl = clean_filter(excl_filters)
    kept = []
    for route in routes:
        if incl and not any(street in incl for street in route.street_names):
            LOGGER.debug("Excluding route [%s], because no inclusive filter matched any street name", route.name)
            continue
        if excl and (hit := next((street for street in route.street_names if street in excl), None)):
            LOGGER.debug("Excluding route [%s], because exclusive filter matched street name %s", route.name, hit)
            continue
        kept.append(route)
    return kept


async def async_get_travel_times(
    client: TomTomClient,
    origin: tuple[float, float],
    destination: tuple[float, float],
    *,
    vehicle_type: str,
    avoid_toll_roads: bool,
    avoid_subscription_roads: bool,
    avoid_ferries: bool,
    realtime: bool,
    units: str = "metric",
    incl_filters: Collection[str] | None = None,
    excl_filters: Collection[str] | None = None,
    time_delta: int = 0,
) -> list[Route]:
    """All routes that pass the filters, best first, distances in the units asked for.

    realtime: live traffic (off: TomTom's historic speeds, what Waze calls statistical). time_delta: leave that many
    minutes from now. TomTom does not route in the past, so a negative delta takes the same time of day a week ahead
    on historic speeds, which is what Waze's statistics give for it too.
    """
    depart_at = None
    traffic = realtime
    if time_delta > 0:
        depart_at = dt_util.now() + timedelta(minutes=time_delta)
    elif time_delta < 0:
        depart_at = dt_util.now() + timedelta(days=7, minutes=time_delta)
        traffic = False
    try:
        routes = await client.async_routes(
            origin,
            destination,
            alternatives=ALTERNATIVES,
            traffic=traffic,
            travel_mode=vehicle_type.lower() if vehicle_type else "car",
            avoid_toll_roads=avoid_toll_roads,
            avoid_ferries=avoid_ferries,
            avoid_vignettes=VIGNETTE_COUNTRIES if avoid_subscription_roads else None,
            depart_at=depart_at,
        )
    except TomTomAuthError:
        raise
    except TomTomQuotaError as err:
        raise TravelTimeError(
            translation_domain=DOMAIN, translation_key="quota_exceeded", translation_placeholders={"error": str(err)}
        ) from err
    except TomTomError as err:
        raise TravelTimeError(
            translation_domain=DOMAIN, translation_key="update_error", translation_placeholders={"error": str(err)}
        ) from err
    if not routes:
        LOGGER.warning("No routes found")
        return routes
    LOGGER.debug("Got routes: %s", routes)
    filtered = filter_routes(routes, incl_filters, excl_filters)
    if not filtered:
        LOGGER.warning("No routes matched your filters")
        return filtered
    if units == IMPERIAL_UNITS:
        filtered = [
            replace(route, distance=DistanceConverter.convert(route.distance, UnitOfLength.KILOMETERS, UnitOfLength.MILES))
            for route in filtered
        ]
    return filtered
