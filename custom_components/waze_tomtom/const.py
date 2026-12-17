"""Constants of the Waze-compatible Travel Time (TomTom) integration.

The option names and values are the ones of Home Assistant's Waze Travel Time integration, so a Waze route moves
over unchanged (settings, automations calling the action, templates reading the attributes).

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

import logging

DOMAIN = "waze_tomtom"
LOGGER = logging.getLogger(__package__)
WAZE_DOMAIN = "waze_travel_time"

ATTRIBUTION = "Powered by TomTom"
CONFIGURATION_URL = "https://developer.tomtom.com/user/me/apps"

CONF_BASE_COORDINATES = "base_coordinates"
CONF_DESTINATION = "destination"
CONF_ORIGIN = "origin"
CONF_INCL_FILTER = "incl_filter"
CONF_EXCL_FILTER = "excl_filter"
CONF_REALTIME = "realtime"
CONF_UNITS = "units"
CONF_VEHICLE_TYPE = "vehicle_type"
CONF_AVOID_TOLL_ROADS = "avoid_toll_roads"
CONF_AVOID_SUBSCRIPTION_ROADS = "avoid_subscription_roads"
CONF_AVOID_FERRIES = "avoid_ferries"
CONF_TIME_DELTA = "time_delta"
CONF_MONTHLY_QUOTA = "monthly_quota"
CONF_WAZE_ENTRY = "waze_entry"
CONF_REFERER = "referer"
CONF_REPLACE_WAZE = "replace_waze"
CONF_MIGRATE_FROM = "migrate_from"

DEFAULT_NAME = "Travel Time"
DEFAULT_TIME_DELTA: dict[str, int] = {"minutes": 0}
DEFAULT_REALTIME = True
DEFAULT_VEHICLE_TYPE = "car"
DEFAULT_FILTER: list[str] = []
DEFAULT_REGION = "us"
# TomTom's free plan: about 20,000 Routing API requests a month (check your key on TomTom's dashboard). A paid plan
# can raise it in the options.
DEFAULT_MONTHLY_QUOTA = 20000
QUOTA_DAYS = 31  # the longest month

IMPERIAL_UNITS = "imperial"
METRIC_UNITS = "metric"
UNITS = [METRIC_UNITS, IMPERIAL_UNITS]

# Waze's regions. TomTom is worldwide: here the region narrows the address search to its countries.
REGIONS = ["us", "na", "eu", "il", "au"]
REGION_COUNTRIES: dict[str, str | None] = {
    "us": "US",
    "na": "US,CA,MX",
    "eu": None,  # every country: Europe has too many to list, and the base coordinates settle the rest
    "il": "IL",
    "au": "AU",
}
# Each region's default point for the address search when no base coordinates are set (Waze's own).
REGION_BASE_COORDS: dict[str, tuple[float, float]] = {
    "us": (40.713, -74.006),
    "na": (40.713, -74.006),
    "eu": (47.498, 19.040),
    "il": (31.768, 35.214),
    "au": (-35.281, 149.128),
}

VEHICLE_TYPES = ["car", "taxi", "motorcycle"]

# Countries whose motorways need a vignette (sticker or e-vignette): what Waze calls subscription roads.
VIGNETTE_COUNTRIES = ["AUT", "BGR", "CHE", "CZE", "HUN", "MDA", "ROU", "SVK", "SVN"]

# Polling. Waze: every 5 minutes at most, stretched when many routes share the monthly quota.
MIN_UPDATE_INTERVAL_MINUTES = 5
QUOTA_RESERVE = 0.1  # kept for the action, manual refreshes and address searches
SECONDS_BETWEEN_API_CALLS = 0.5
ALTERNATIVES = 2  # TomTom: the best route plus two alternatives, three routes as with Waze

DEFAULT_OPTIONS: dict[str, str | bool | int | list[str] | dict[str, int]] = {
    CONF_REALTIME: DEFAULT_REALTIME,
    CONF_VEHICLE_TYPE: DEFAULT_VEHICLE_TYPE,
    CONF_UNITS: METRIC_UNITS,
    CONF_AVOID_FERRIES: False,
    CONF_AVOID_SUBSCRIPTION_ROADS: False,
    CONF_AVOID_TOLL_ROADS: False,
    CONF_INCL_FILTER: DEFAULT_FILTER,
    CONF_EXCL_FILTER: DEFAULT_FILTER,
    CONF_TIME_DELTA: DEFAULT_TIME_DELTA,
    CONF_MONTHLY_QUOTA: DEFAULT_MONTHLY_QUOTA,
}
