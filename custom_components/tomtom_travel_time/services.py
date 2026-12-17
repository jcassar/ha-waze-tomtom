"""The tomtom_travel_time.get_travel_times action: Waze's get_travel_times, same fields, same answer.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_REGION
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import TomTomAuthError, TomTomClient, TomTomError
from .const import (
    CONF_AVOID_FERRIES,
    CONF_AVOID_SUBSCRIPTION_ROADS,
    CONF_AVOID_TOLL_ROADS,
    CONF_BASE_COORDINATES,
    CONF_DESTINATION,
    CONF_EXCL_FILTER,
    CONF_INCL_FILTER,
    CONF_ORIGIN,
    CONF_REALTIME,
    CONF_TIME_DELTA,
    CONF_UNITS,
    CONF_VEHICLE_TYPE,
    DEFAULT_REGION,
    DEFAULT_VEHICLE_TYPE,
    DOMAIN,
    METRIC_UNITS,
    REGIONS,
    UNITS,
    VEHICLE_TYPES,
)
from .travel import (
    TravelTimeError,
    async_get_travel_times,
    async_resolve_place,
    base_coordinates_to_tuple,
    time_delta_minutes,
)

SERVICE_GET_TRAVEL_TIMES = "get_travel_times"
ATTR_CONFIG_ENTRY_ID = "config_entry_id"

SERVICE_GET_TRAVEL_TIMES_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_ORIGIN): cv.string,
        vol.Required(CONF_DESTINATION): cv.string,
        vol.Optional(CONF_REGION, default=DEFAULT_REGION): vol.All(vol.Lower, vol.In(REGIONS)),
        vol.Optional(CONF_REALTIME, default=False): cv.boolean,
        vol.Optional(CONF_VEHICLE_TYPE, default=DEFAULT_VEHICLE_TYPE): vol.All(vol.Lower, vol.In(VEHICLE_TYPES)),
        vol.Optional(CONF_UNITS, default=METRIC_UNITS): vol.All(vol.Lower, vol.In(UNITS)),
        vol.Optional(CONF_AVOID_TOLL_ROADS, default=False): cv.boolean,
        vol.Optional(CONF_AVOID_SUBSCRIPTION_ROADS, default=False): cv.boolean,
        vol.Optional(CONF_AVOID_FERRIES, default=False): cv.boolean,
        vol.Optional(CONF_INCL_FILTER): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional(CONF_EXCL_FILTER): vol.All(cv.ensure_list, [cv.string]),
        vol.Optional(CONF_TIME_DELTA): vol.Any({str: vol.Coerce(float)}, vol.Coerce(int)),
        vol.Optional(CONF_BASE_COORDINATES): vol.Schema(
            {vol.Required("latitude"): cv.latitude, vol.Required("longitude"): cv.longitude}, extra=vol.ALLOW_EXTRA
        ),
        vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
    }
)


def _client(call: ServiceCall) -> TomTomClient:
    """The client of the chosen route's entry, else of the first loaded one: the action uses its API key."""
    hass = call.hass
    entries = [e for e in hass.config_entries.async_entries(DOMAIN) if e.state is ConfigEntryState.LOADED]
    if wanted := call.data.get(ATTR_CONFIG_ENTRY_ID):
        entries = [e for e in entries if e.entry_id == wanted]
    if not entries:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_entry")
    return entries[0].runtime_data.client


async def async_get_travel_times_service(call: ServiceCall) -> ServiceResponse:
    """Every route between two places that passes the filters: name, distance, duration, street names."""
    hass = call.hass
    data = call.data
    client = _client(call)
    region = data[CONF_REGION]
    base = base_coordinates_to_tuple(data.get(CONF_BASE_COORDINATES))
    try:
        origin = await async_resolve_place(hass, client, data[CONF_ORIGIN], region=region, base_coordinates=base)
        destination = await async_resolve_place(
            hass, client, data[CONF_DESTINATION], region=region, base_coordinates=base
        )
        routes = await async_get_travel_times(
            client,
            origin.coordinates,
            destination.coordinates,
            vehicle_type=data[CONF_VEHICLE_TYPE],
            avoid_toll_roads=data[CONF_AVOID_TOLL_ROADS],
            avoid_subscription_roads=data[CONF_AVOID_SUBSCRIPTION_ROADS],
            avoid_ferries=data[CONF_AVOID_FERRIES],
            realtime=data[CONF_REALTIME],
            units=data[CONF_UNITS],
            incl_filters=data.get(CONF_INCL_FILTER),
            excl_filters=data.get(CONF_EXCL_FILTER),
            time_delta=time_delta_minutes(data.get(CONF_TIME_DELTA)),
        )
    except TravelTimeError:
        raise
    except TomTomAuthError as err:
        raise TravelTimeError(translation_domain=DOMAIN, translation_key="auth_failed") from err
    except TomTomError as err:
        raise TravelTimeError(
            translation_domain=DOMAIN, translation_key="update_error", translation_placeholders={"error": str(err)}
        ) from err
    return {"routes": [route.as_dict() for route in routes]}


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Registers the action once, for every route."""
    hass.services.async_register(
        DOMAIN,
        SERVICE_GET_TRAVEL_TIMES,
        async_get_travel_times_service,
        SERVICE_GET_TRAVEL_TIMES_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
