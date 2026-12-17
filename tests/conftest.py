"""Fixtures: a made-up TomTom answering geocode and calculateRoute on a mocked HTTP session.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

import copy
import re
from typing import Any

import pytest

from homeassistant.const import CONF_API_KEY, CONF_NAME, CONF_REGION
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker, AiohttpClientMockResponse

from custom_components.tomtom_travel_time.const import (
    CONF_DESTINATION,
    CONF_ORIGIN,
    DEFAULT_OPTIONS,
    DOMAIN,
)

KEY = "test-key-0123456789abcdef"
# Made-up places: the Texas State Capitol and the airport, public landmarks.
ORIGIN = "30.2747,-97.7404"
DESTINATION = "30.1975,-97.6664"
ADDRESS = "1100 Congress Ave, Austin"
ADDRESS_POS = {"lat": 30.27472, "lon": -97.74037}


def instruction(offset: int, street: str | None = None, numbers: list[str] | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {"routeOffsetInMeters": offset, "travelTimeInSeconds": offset // 20}
    if street:
        out["street"] = street
    if numbers:
        out["roadNumbers"] = numbers
    return out


def route(minutes: float, meters: int, streets: list[tuple[int, str | None, list[str] | None]], delay: int = 0) -> dict:
    return {
        "summary": {
            "lengthInMeters": meters,
            "travelTimeInSeconds": int(minutes * 60),
            "trafficDelayInSeconds": delay,
            "noTrafficTravelTimeInSeconds": int(minutes * 60) - delay,
            "departureTime": "2026-12-17T08:00:00-06:00",
            "arrivalTime": "2026-12-17T08:20:00-06:00",
        },
        "guidance": {"instructions": [instruction(o, s, n) for o, s, n in streets]},
    }


ROUTES = {
    "routes": [
        route(18.5, 14000, [(0, "Congress Ave", None), (500, "E Cesar Chavez St", None),
                            (1500, "N Interstate 35 Frontage Rd", ["I-35"]), (8000, "E Ben White Blvd", ["SR-71"]),
                            (13500, "Presidential Blvd", None), (14000, None, None)], delay=120),
        route(21.0, 16000, [(0, "Congress Ave", None), (2000, "S Congress Ave", None),
                            (6000, "E Ben White Blvd", ["SR-71"]), (15500, "Presidential Blvd", None)]),
        route(24.0, 19000, [(0, "Congress Ave", None), (1000, "Toll Road", ["SR-130"]),
                            (18000, "Presidential Blvd", None)]),
    ]
}


class FakeTomTom:
    """Answers TomTom's two endpoints; records the requests."""

    def __init__(self) -> None:
        self.routes: dict[str, Any] = copy.deepcopy(ROUTES)
        self.route_status = 200
        self.route_body: str | None = None
        self.geocode_status = 200
        self.geocode_results: list[dict[str, Any]] = [{"position": ADDRESS_POS}]
        self.calls: list[tuple[str, str, dict[str, Any], Any]] = []
        self.exception: Exception | None = None

    def install(self, aioclient_mock: AiohttpClientMocker) -> None:
        aioclient_mock.get(re.compile(r"https://api\.tomtom\.com/search/2/search/.*"), side_effect=self._geocode)
        for register in (aioclient_mock.get, aioclient_mock.post):
            register(re.compile(r"https://api\.tomtom\.com/routing/1/calculateRoute/.*"), side_effect=self._route)

    async def _geocode(self, method: str, url: Any, data: Any) -> AiohttpClientMockResponse:
        self.calls.append(("geocode", str(url), dict(url.query), data))
        if self.exception:
            raise self.exception
        if self.geocode_status != 200:
            return AiohttpClientMockResponse(method, url, status=self.geocode_status, text="Developer Inactive")
        return AiohttpClientMockResponse(method, url, json={"results": self.geocode_results})

    async def _route(self, method: str, url: Any, data: Any) -> AiohttpClientMockResponse:
        self.calls.append(("route", str(url), dict(url.query), data))
        if self.exception:
            raise self.exception
        if self.route_status != 200:
            return AiohttpClientMockResponse(method, url, status=self.route_status, text=self.route_body or "")
        return AiohttpClientMockResponse(method, url, json=self.routes)

    def route_calls(self) -> list[tuple[str, str, dict[str, Any], Any]]:
        return [call for call in self.calls if call[0] == "route"]


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Loads custom_components/."""


@pytest.fixture(autouse=True)
def no_pause(monkeypatch: pytest.MonkeyPatch) -> None:
    """No half-second pause between TomTom calls in the tests."""
    monkeypatch.setattr("custom_components.tomtom_travel_time.coordinator.SECONDS_BETWEEN_API_CALLS", 0)


@pytest.fixture
def tomtom(aioclient_mock: AiohttpClientMocker) -> FakeTomTom:
    fake = FakeTomTom()
    fake.install(aioclient_mock)
    return fake


@pytest.fixture
def entry_data() -> dict[str, Any]:
    return {CONF_NAME: "To the airport", CONF_ORIGIN: ORIGIN, CONF_DESTINATION: DESTINATION, CONF_REGION: "us",
            CONF_API_KEY: KEY, "referer": "example.com"}


@pytest.fixture
def config_entry(hass: HomeAssistant, entry_data: dict[str, Any]) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, title="To the airport", data=entry_data, options=dict(DEFAULT_OPTIONS))
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
async def loaded_entry(hass: HomeAssistant, config_entry: MockConfigEntry, tomtom: FakeTomTom) -> MockConfigEntry:
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry
