"""The get_travel_times action, and the TomTom client's corners.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.waze_tomtom.api import (
    TomTomClient,
    TomTomError,
    _error_message,
    parse_coordinates,
    referer_url,
    street_names,
)
from custom_components.waze_tomtom.const import DOMAIN
from custom_components.waze_tomtom.travel import clean_filter, time_delta_minutes

from .conftest import ADDRESS, DESTINATION, ORIGIN, FakeTomTom


async def test_get_travel_times(hass: HomeAssistant, loaded_entry: MockConfigEntry, tomtom: FakeTomTom) -> None:
    response = await hass.services.async_call(
        DOMAIN,
        "get_travel_times",
        {"origin": ADDRESS, "destination": DESTINATION, "region": "US", "units": "imperial", "realtime": True,
         "excl_filter": ["SR-130"], "time_delta": {"hours": 0, "minutes": 15},
         "base_coordinates": {"latitude": 30.2, "longitude": -97.7}},
        blocking=True,
        return_response=True,
    )
    routes = response["routes"]
    assert len(routes) == 2  # the one by SR-130 is filtered out
    assert set(routes[0]) >= {"name", "distance", "duration", "street_names"}
    assert routes[0]["duration"] == 18.5
    assert round(routes[0]["distance"], 2) == 8.7
    geocode = [c for c in tomtom.calls if c[0] == "geocode"][-1][2]
    assert geocode["lat"] == "30.200000"


async def test_search_near_home_by_default(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, tomtom: FakeTomTom
) -> None:
    hass.config.latitude, hass.config.longitude = 30.4, -97.8
    await hass.services.async_call(
        DOMAIN, "get_travel_times", {"origin": "An airport", "destination": DESTINATION},
        blocking=True, return_response=True,
    )
    geocode = [c for c in tomtom.calls if c[0] == "geocode"][-1][2]
    assert (geocode["lat"], geocode["lon"]) == ("30.400000", "-97.800000")
    hass.config.latitude, hass.config.longitude = 0, 0
    await hass.services.async_call(
        DOMAIN, "get_travel_times", {"origin": "Another airport", "destination": DESTINATION},
        blocking=True, return_response=True,
    )
    geocode = [c for c in tomtom.calls if c[0] == "geocode"][-1][2]
    assert geocode["lat"] == "40.713000"


async def test_get_travel_times_errors(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, tomtom: FakeTomTom
) -> None:
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "get_travel_times", {"origin": ORIGIN, "destination": DESTINATION, "config_entry_id": "nope"},
            blocking=True, return_response=True,
        )
    tomtom.route_status = 403
    tomtom.route_body = "Developer Inactive"
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            DOMAIN, "get_travel_times", {"origin": ORIGIN, "destination": DESTINATION},
            blocking=True, return_response=True,
        )
    tomtom.route_status = 403
    tomtom.route_body = "Over the rate limit"
    with pytest.raises(HomeAssistantError, match="used up"):
        await hass.services.async_call(
            DOMAIN, "get_travel_times", {"origin": ORIGIN, "destination": DESTINATION},
            blocking=True, return_response=True,
        )
    tomtom.route_status = 200
    tomtom.geocode_status = 500
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            DOMAIN, "get_travel_times", {"origin": "Somewhere new", "destination": DESTINATION},
            blocking=True, return_response=True,
        )


async def test_client_bad_answers(hass: HomeAssistant, aioclient_mock) -> None:
    session = aioclient_mock.create_session(hass.loop)
    try:
        aioclient_mock.get("https://api.tomtom.com/routing/1/calculateRoute/1.000000,2.000000:3.000000,4.000000/json",
                            text="not json")
        client = TomTomClient(session, "k")
        with pytest.raises(TomTomError, match="not JSON"):
            await client.async_routes((1, 2), (3, 4))
        aioclient_mock.clear_requests()
        aioclient_mock.get("https://api.tomtom.com/routing/1/calculateRoute/1.000000,2.000000:3.000000,4.000000/json",
                            json=[1])
        with pytest.raises(TomTomError, match="unexpected"):
            await client.async_routes((1, 2), (3, 4))
        aioclient_mock.clear_requests()
        aioclient_mock.get("https://api.tomtom.com/routing/1/calculateRoute/1.000000,2.000000:3.000000,4.000000/json",
                            status=502, text="")
        with pytest.raises(TomTomError, match="HTTP 502"):
            await client.async_routes((1, 2), (3, 4))
    finally:
        await session.close()


def test_helpers() -> None:
    assert referer_url("example.com") == "https://example.com/"
    assert referer_url("https://example.com/") == "https://example.com/"
    assert parse_coordinates("30.1, -97.2") == (30.1, -97.2)
    assert parse_coordinates("95,10") is None
    assert parse_coordinates("zone.home") is None
    assert parse_coordinates(None) is None
    assert clean_filter(None) == []
    assert clean_filter(" I-35 ") == ["I-35"]
    assert time_delta_minutes(None) == 0
    assert time_delta_minutes(-15) == -15
    assert time_delta_minutes({"hours": 1, "minutes": -5}) == 55
    assert _error_message('{"error": "bad"}') == "bad"
    assert _error_message('{"errorText": "worse"}') == "worse"
    assert _error_message('{"detailedError": {"message": "m"}}') == "m"
    assert _error_message('{"error": {"message": "x"}}') == "x"
    assert _error_message("[1]") == "[1]"
    assert street_names(None, 0) == ([], "")
    names, name = street_names(
        {"instructions": [{"routeOffsetInMeters": 0, "street": "A St"},
                          {"routeOffsetInMeters": 100, "roadNumbers": ["US-1"], "street": "Main"},
                          {"routeOffsetInMeters": 900}]},
        1000,
    )
    assert names == ["A St", "US-1", "Main"]
    assert name == "A St; US-1"
