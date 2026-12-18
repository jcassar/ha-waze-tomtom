"""The config flow (new route, copied from Waze, reconfigure, re-authenticate) and the options.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from homeassistant import config_entries
from homeassistant.const import CONF_API_KEY, CONF_NAME, CONF_REGION
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.waze_tomtom.const import (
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
    CONF_WAZE_ENTRY,
    DEFAULT_MONTHLY_QUOTA,
    DOMAIN,
)

from .conftest import ADDRESS, DESTINATION, KEY, ORIGIN, FakeTomTom

ROUTE = {CONF_NAME: "Work", CONF_ORIGIN: ORIGIN, CONF_DESTINATION: DESTINATION, CONF_REGION: "us", CONF_API_KEY: KEY}


@pytest.fixture(autouse=True)
def no_setup():
    with patch("custom_components.waze_tomtom.async_setup_entry", return_value=True):
        yield


async def test_new_route(hass: HomeAssistant, tomtom: FakeTomTom) -> None:
    hass.config.units = __import__("homeassistant.util.unit_system", fromlist=["x"]).US_CUSTOMARY_SYSTEM
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "route"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**ROUTE, CONF_API_KEY: f" {KEY} "})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Work"
    assert result["data"][CONF_API_KEY] == KEY
    assert result["options"][CONF_UNITS] == "imperial"
    assert result["options"][CONF_MONTHLY_QUOTA] == DEFAULT_MONTHLY_QUOTA
    assert CONF_BASE_COORDINATES in result["options"]


async def test_key_suggested_for_the_next_route(hass: HomeAssistant, tomtom: FakeTomTom, config_entry) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    key_field = next(k for k in result["data_schema"].schema if k == CONF_API_KEY)
    assert key_field.description["suggested_value"] == KEY


@pytest.mark.parametrize(
    ("status", "body", "results", "field", "error"),
    [
        (403, "Developer Inactive", None, CONF_API_KEY, "invalid_auth"),
        (403, '{"detailedError": {"code": "InvalidReferer", "message": "invalid Referer"}}', None, "referer",
         "invalid_referer"),
        (429, "too many", None, "base", "quota_exceeded"),
        (500, "boom", None, "base", "cannot_connect"),
        (400, '{"detailedError": {"code": "NO_ROUTE_FOUND", "message": "x"}}', None, "base", "no_route"),
        (200, None, [], CONF_ORIGIN, "unknown_place"),
    ],
)
async def test_route_errors(
    hass: HomeAssistant, tomtom: FakeTomTom, status: int, body: str | None, results: Any, field: str, error: str
) -> None:
    tomtom.route_status = status
    tomtom.route_body = body
    route = dict(ROUTE)
    if results is not None:
        tomtom.geocode_results = results
        route[CONF_ORIGIN] = "Nowhere"
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], route)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {field: error}
    # Fixed: it goes through.
    tomtom.route_status = 200
    tomtom.geocode_results = [{"position": {"lat": 30.0, "lon": -97.0}}]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], route)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_errors_on_destination_and_geocode(hass: HomeAssistant, tomtom: FakeTomTom) -> None:
    tomtom.geocode_results = []
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**ROUTE, CONF_DESTINATION: "Nowhere"})
    assert result["errors"] == {CONF_DESTINATION: "unknown_place"}
    tomtom.geocode_status = 403
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**ROUTE, CONF_ORIGIN: ADDRESS})
    assert result["errors"] == {CONF_API_KEY: "invalid_auth"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**ROUTE, CONF_DESTINATION: ADDRESS})
    assert result["errors"] == {CONF_API_KEY: "invalid_auth"}
    tomtom.geocode_status = 200
    tomtom.exception = TimeoutError()
    result = await hass.config_entries.flow.async_configure(result["flow_id"], ROUTE)
    assert result["errors"] == {"base": "cannot_connect"}
    tomtom.exception = None
    with patch(
        "custom_components.waze_tomtom.api.TomTomClient.async_routes", side_effect=RuntimeError("boom")
    ):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], ROUTE)
    assert result["errors"] == {"base": "unknown"}


async def test_copy_from_waze(hass: HomeAssistant, tomtom: FakeTomTom) -> None:
    waze = MockConfigEntry(
        domain="waze_travel_time",
        title="Travel to work",
        data={CONF_NAME: "Travel to work", CONF_ORIGIN: ORIGIN, CONF_DESTINATION: DESTINATION, CONF_REGION: "US"},
        options={
            CONF_REALTIME: False,
            CONF_VEHICLE_TYPE: "taxi",
            CONF_UNITS: "imperial",
            CONF_AVOID_TOLL_ROADS: True,
            CONF_INCL_FILTER: [""],
            CONF_EXCL_FILTER: ["I-35", ""],
            CONF_TIME_DELTA: {"minutes": 10},
        },
    )
    waze.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "waze"})
    assert result["step_id"] == "waze"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_WAZE_ENTRY: waze.entry_id})
    assert result["step_id"] == "route"
    suggested = {str(k): k.description["suggested_value"] for k in result["data_schema"].schema if k.description}
    assert suggested[CONF_NAME] == "Travel to work"
    assert suggested[CONF_REGION] == "us"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_NAME: "Travel to work", CONF_ORIGIN: ORIGIN, CONF_DESTINATION: DESTINATION, CONF_REGION: "us",
         CONF_API_KEY: KEY},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    options = result["options"]
    assert options[CONF_VEHICLE_TYPE] == "taxi"
    assert options[CONF_REALTIME] is False
    assert options[CONF_INCL_FILTER] == []
    assert options[CONF_EXCL_FILTER] == ["I-35"]
    assert options[CONF_TIME_DELTA] == {"minutes": 10}
    assert result["data"]["migrate_from"] == waze.entry_id
    # Without "Replace the Waze route": a plain copy.
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "waze"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_WAZE_ENTRY: waze.entry_id, "replace_waze": False}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_NAME: "Copy", CONF_ORIGIN: ORIGIN, CONF_DESTINATION: DESTINATION, CONF_REGION: "us", CONF_API_KEY: KEY},
    )
    assert "migrate_from" not in result["data"]
    # The menu's other choice: a new route.
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "route"})
    assert result["step_id"] == "route"


async def test_reconfigure(hass: HomeAssistant, tomtom: FakeTomTom, config_entry: MockConfigEntry) -> None:
    result = await config_entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "route"
    schema = result["data_schema"].schema
    suggested = {str(k): (k.description or {}).get("suggested_value") for k in schema}
    assert suggested[CONF_API_KEY] == KEY and suggested["referer"] == "example.com"
    other = MockConfigEntry(domain=DOMAIN, title="Other", data={**config_entry.data, CONF_NAME: "Other"})
    other.add_to_hass(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_NAME: "Renamed", CONF_ORIGIN: DESTINATION, CONF_DESTINATION: ORIGIN, CONF_REGION: "na",
         CONF_API_KEY: KEY, "referer": "example.com"},
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.title == "Renamed"
    assert config_entry.data[CONF_REGION] == "na"
    assert config_entry.data[CONF_API_KEY] == KEY
    assert other.data[CONF_API_KEY] == KEY


async def test_reconfigure_key_and_domain(
    hass: HomeAssistant, tomtom: FakeTomTom, config_entry: MockConfigEntry
) -> None:
    """A new key and allowed domain: checked, saved, and given to the routes that shared the old key."""
    other = MockConfigEntry(domain=DOMAIN, title="Other", data={**config_entry.data, CONF_NAME: "Other"})
    other.add_to_hass(hass)
    third = MockConfigEntry(domain=DOMAIN, title="Third", data={**config_entry.data, CONF_API_KEY: "another"})
    third.add_to_hass(hass)
    route = {CONF_NAME: "Route", CONF_ORIGIN: ORIGIN, CONF_DESTINATION: DESTINATION, CONF_REGION: "us"}
    result = await config_entry.start_reconfigure_flow(hass)
    tomtom.route_status = 403
    tomtom.route_body = "Developer Inactive"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**route, CONF_API_KEY: "bad"})
    assert result["errors"] == {CONF_API_KEY: "invalid_auth"}
    assert config_entry.data[CONF_API_KEY] == KEY
    tomtom.route_status = 200
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {**route, CONF_API_KEY: " new-key "})
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.data[CONF_API_KEY] == "new-key"
    assert config_entry.data["referer"] == ""
    assert other.data[CONF_API_KEY] == "new-key" and other.data["referer"] == ""
    assert third.data[CONF_API_KEY] == "another" and third.data["referer"] == "example.com"


async def test_reauth(hass: HomeAssistant, tomtom: FakeTomTom, config_entry: MockConfigEntry) -> None:
    other = MockConfigEntry(domain=DOMAIN, title="Other", data={**config_entry.data, CONF_NAME: "Other"})
    other.add_to_hass(hass)
    third = MockConfigEntry(domain=DOMAIN, title="Third", data={**config_entry.data, CONF_API_KEY: "another"})
    third.add_to_hass(hass)
    result = await config_entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    tomtom.route_status = 403
    tomtom.route_body = "Developer Inactive"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_KEY: "bad"})
    assert result["errors"] == {CONF_API_KEY: "invalid_auth"}
    tomtom.route_status = 200
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {CONF_API_KEY: "new-key"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert config_entry.data[CONF_API_KEY] == "new-key"
    assert other.data[CONF_API_KEY] == "new-key"
    assert third.data[CONF_API_KEY] == "another"


async def test_options(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    assert result["step_id"] == "init"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_VEHICLE_TYPE: "motorcycle", CONF_UNITS: "metric", CONF_INCL_FILTER: ["", " I-35 "],
         CONF_MONTHLY_QUOTA: 5000},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    options = config_entry.options
    assert options[CONF_INCL_FILTER] == ["I-35"]
    assert options[CONF_EXCL_FILTER] == []
    assert options[CONF_TIME_DELTA] == {"minutes": 0}
    assert options[CONF_MONTHLY_QUOTA] == 5000
    assert options[CONF_REALTIME] is False
    assert options[CONF_VEHICLE_TYPE] == "motorcycle"


async def test_every_waze_setting_in_the_ui(
    hass: HomeAssistant, tomtom: FakeTomTom, config_entry: MockConfigEntry
) -> None:
    """Every Waze Travel Time setting is a field of a UI form, with a label: nothing needs YAML."""
    strings = json.loads((Path(__file__).parents[1] / "custom_components" / DOMAIN / "strings.json").read_text("utf-8"))
    waze_options = {
        CONF_REALTIME, CONF_VEHICLE_TYPE, CONF_UNITS, CONF_AVOID_TOLL_ROADS, CONF_AVOID_SUBSCRIPTION_ROADS,
        CONF_AVOID_FERRIES, CONF_INCL_FILTER, CONF_EXCL_FILTER, CONF_TIME_DELTA, CONF_BASE_COORDINATES,
    }
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    fields = {str(key) for key in result["data_schema"].schema}
    assert waze_options <= fields
    assert fields <= set(strings["options"]["step"]["init"]["data"])
    result = await config_entry.start_reconfigure_flow(hass)
    fields = {str(key) for key in result["data_schema"].schema}
    assert {CONF_NAME, CONF_ORIGIN, CONF_DESTINATION, CONF_REGION, CONF_API_KEY, "referer"} <= fields
    assert fields <= set(strings["config"]["step"]["route"]["data"])
