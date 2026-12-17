"""TomTom's Routing API (calculateRoute) and Search API (fuzzy search), with the key in the query string.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

import asyncio
from dataclasses import asdict, dataclass, field
from datetime import datetime
import json
import re
from typing import Any
from urllib.parse import quote

import aiohttp

API_URL = "https://api.tomtom.com"
TIMEOUT = aiohttp.ClientTimeout(total=30)

COORDS = re.compile(r"^\s*([-+]?\d{1,2}(?:\.\d+)?)\s*,\s*([-+]?\d{1,3}(?:\.\d+)?)\s*$")
# TomTom refuses a bad key with 403 and one of these, and an exhausted plan or a burst with 403/429 and others.
AUTH_MARKERS = ("developer inactive", "not authorized", "invalid key", "account inactive", "forbidden")
QUOTA_MARKERS = ("over the rate limit", "over qps", "quota", "rate limit", "limit exceeded")


class TomTomError(Exception):
    """TomTom answered with an error, or something unexpected."""


class TomTomConnectionError(TomTomError):
    """TomTom could not be reached."""


class TomTomAuthError(TomTomError):
    """The API key was refused."""


class TomTomQuotaError(TomTomError):
    """The plan's daily requests are used up, or too many requests at once."""


class TomTomNotFoundError(TomTomError):
    """An address TomTom does not know."""


@dataclass(frozen=True)
class Route:
    """One route, in Waze's shape (name, distance in km, duration in minutes, street names) plus TomTom's extras."""

    name: str
    distance: float
    duration: float
    street_names: list[str] = field(default_factory=list)
    traffic_delay: float = 0.0
    no_traffic_duration: float | None = None
    departure_time: str | None = None
    arrival_time: str | None = None

    def as_dict(self) -> dict[str, Any]:
        """The action's answer for one route."""
        return asdict(self)


def parse_coordinates(value: str | None) -> tuple[float, float] | None:
    """(lat, lon) from "30.27,-97.74", or None when the text is not a pair of valid coordinates."""
    if not isinstance(value, str) or not (match := COORDS.match(value)):
        return None
    lat, lon = float(match.group(1)), float(match.group(2))
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return lat, lon


def referer_url(value: str) -> str:
    """https://example.com/ from "example.com" or a full address."""
    value = value.strip()
    if "://" not in value:
        value = f"https://{value}"
    return value if value.endswith("/") else f"{value}/"


def _label(instruction: dict[str, Any]) -> str | None:
    """The name a driver knows a road by: its number (I-35) when it has one, else its street name."""
    numbers = [n for n in instruction.get("roadNumbers") or [] if n]
    if numbers:
        return str(numbers[0])
    street = instruction.get("street")
    return str(street) if street else None


def street_names(guidance: dict[str, Any] | None, length: int) -> tuple[list[str], str]:
    """(street names in driving order, route name) from TomTom's text instructions.

    Every instruction names the road taken after it, from its offset to the next instruction's. The street names
    are each road's numbers and street name, once each; the route's name is its two longest roads, like Waze's.
    """
    instructions = (guidance or {}).get("instructions") or []
    names: list[str] = []
    lengths: dict[str, int] = {}
    for index, instruction in enumerate(instructions):
        for name in [*(instruction.get("roadNumbers") or []), instruction.get("street")]:
            if name and name not in names:
                names.append(str(name))
        label = _label(instruction)
        if not label:
            continue
        start = instruction.get("routeOffsetInMeters") or 0
        end = instructions[index + 1].get("routeOffsetInMeters", length) if index + 1 < len(instructions) else length
        lengths[label] = lengths.get(label, 0) + max(0, int(end) - int(start))
    longest = sorted((item for item in lengths.items() if item[1] > 0), key=lambda item: -item[1])[:2]
    route_name = "; ".join(name for name, _ in sorted(longest, key=lambda item: names.index(item[0])))
    return names, route_name


def parse_route(route: dict[str, Any]) -> Route:
    """A Route from one of calculateRoute's routes."""
    summary = route.get("summary") or {}
    length = int(summary.get("lengthInMeters") or 0)
    names, name = street_names(route.get("guidance"), length)
    no_traffic = summary.get("noTrafficTravelTimeInSeconds")
    return Route(
        name=name,
        distance=length / 1000.0,
        duration=float(summary.get("travelTimeInSeconds") or 0) / 60.0,
        street_names=names,
        traffic_delay=float(summary.get("trafficDelayInSeconds") or 0) / 60.0,
        no_traffic_duration=None if no_traffic is None else float(no_traffic) / 60.0,
        departure_time=summary.get("departureTime"),
        arrival_time=summary.get("arrivalTime"),
    )


class TomTomClient:
    """Calls TomTom with one API key."""

    def __init__(self, session: aiohttp.ClientSession, api_key: str, referer: str | None = None) -> None:
        self._session = session
        self._key = api_key.strip()
        # A key limited to some domains is only taken with a Referer of one of them.
        self._headers = {"Referer": referer_url(referer)} if referer and referer.strip() else {}

    async def _request(
        self, method: str, path: str, params: list[tuple[str, str]], body: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        params = [("key", self._key), *params]
        try:
            async with self._session.request(
                method, f"{API_URL}{path}", params=params, json=body, headers=self._headers, timeout=TIMEOUT
            ) as response:
                text = await response.text()
                status = response.status
        except (TimeoutError, asyncio.TimeoutError, aiohttp.ClientError) as err:
            raise TomTomConnectionError(str(err) or type(err).__name__) from err
        if status == 200:
            try:
                data = json.loads(text)
            except ValueError as err:
                raise TomTomError("TomTom answered with something that is not JSON") from err
            if not isinstance(data, dict):
                raise TomTomError("TomTom answered with something unexpected")
            return data
        message = _error_message(text)
        lowered = message.lower()
        if status == 429 or any(marker in lowered for marker in QUOTA_MARKERS):
            raise TomTomQuotaError(message or f"HTTP {status}")
        if status in (401, 403) or any(marker in lowered for marker in AUTH_MARKERS):
            raise TomTomAuthError(message or f"HTTP {status}")
        if status == 400 and ("no_route_found" in lowered or "no route" in lowered):
            raise TomTomNotFoundError(message)
        raise TomTomError(f"HTTP {status}: {message}" if message else f"HTTP {status}")

    async def async_geocode(
        self,
        address: str,
        *,
        bias: tuple[float, float] | None = None,
        countries: str | None = None,
    ) -> tuple[float, float]:
        """(lat, lon) of an address or a place's name (TomTom's fuzzy search, as Waze's search finds both), the
        match nearest the bias point first."""
        params: list[tuple[str, str]] = [("limit", "1")]
        if bias is not None:
            params += [("lat", f"{bias[0]:.6f}"), ("lon", f"{bias[1]:.6f}")]
        if countries:
            params.append(("countrySet", countries))
        query = quote(address.strip().replace("/", " "), safe="")
        data = await self._request("GET", f"/search/2/search/{query}.json", params)
        results = data.get("results") or []
        position = results[0].get("position") if results else None
        if not position or "lat" not in position or "lon" not in position:
            raise TomTomNotFoundError(f"No place found for {address!r}")
        return float(position["lat"]), float(position["lon"])

    async def async_routes(
        self,
        origin: tuple[float, float],
        destination: tuple[float, float],
        *,
        alternatives: int = 2,
        traffic: bool = True,
        travel_mode: str = "car",
        avoid_toll_roads: bool = False,
        avoid_ferries: bool = False,
        avoid_vignettes: list[str] | None = None,
        depart_at: datetime | None = None,
    ) -> list[Route]:
        """The best route and its alternatives, best first; [] when there is no route."""
        locations = f"{origin[0]:.6f},{origin[1]:.6f}:{destination[0]:.6f},{destination[1]:.6f}"
        params: list[tuple[str, str]] = [
            ("maxAlternatives", str(alternatives)),
            ("traffic", "true" if traffic else "false"),
            ("travelMode", travel_mode),
            ("instructionsType", "text"),
            ("language", "en-US"),
            ("computeTravelTimeFor", "all"),
        ]
        if avoid_toll_roads:
            params.append(("avoid", "tollRoads"))
        if avoid_ferries:
            params.append(("avoid", "ferries"))
        if depart_at is not None:
            params.append(("departAt", depart_at.isoformat(timespec="seconds")))
        path = f"/routing/1/calculateRoute/{locations}/json"
        try:
            if avoid_vignettes:  # only in a POST body; TomTom refuses an empty one, so GET otherwise
                data = await self._request("POST", path, params, {"avoidVignette": list(avoid_vignettes)})
            else:
                data = await self._request("GET", path, params)
        except TomTomNotFoundError:
            return []
        return [parse_route(route) for route in data.get("routes") or []]


def _error_message(text: str) -> str:
    """TomTom's error text: detailedError.message, error.description, errorText, or the body itself."""
    try:
        data = json.loads(text)
    except ValueError:
        return text.strip()[:300]
    if isinstance(data, dict):
        detailed = data.get("detailedError")
        if isinstance(detailed, dict) and detailed.get("message"):
            code = detailed.get("code")
            return f"{code}: {detailed['message']}" if code else str(detailed["message"])
        error = data.get("error")
        if isinstance(error, dict):
            return str(error.get("description") or error.get("message") or error)
        if isinstance(error, str):
            return error
        for key in ("errorText", "message", "description"):
            if data.get(key):
                return str(data[key])
    return text.strip()[:300]
