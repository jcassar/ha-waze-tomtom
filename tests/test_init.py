"""Setup, the sensor, polling and diagnostics.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_API_KEY, CONF_NAME, CONF_REGION
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    MockModule,
    async_fire_time_changed,
    mock_integration,
)
from pytest_homeassistant_custom_component.components.diagnostics import get_diagnostics_for_config_entry

from custom_components.waze_tomtom.const import (
    CONF_AVOID_FERRIES,
    CONF_AVOID_SUBSCRIPTION_ROADS,
    CONF_AVOID_TOLL_ROADS,
    CONF_MONTHLY_QUOTA,
    CONF_DESTINATION,
    CONF_EXCL_FILTER,
    CONF_INCL_FILTER,
    CONF_ORIGIN,
    CONF_REALTIME,
    CONF_TIME_DELTA,
    CONF_UNITS,
    CONF_VEHICLE_TYPE,
    DEFAULT_OPTIONS,
    DOMAIN,
)
from custom_components.waze_tomtom.coordinator import polling_interval

from .conftest import ADDRESS, KEY, FakeTomTom



def sensor_id(hass: HomeAssistant, entry: MockConfigEntry) -> str:
    """The route's sensor: its entity ID depends on Home Assistant's naming rules, its unique ID does not."""
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, entry.entry_id)
    assert entity_id is not None
    return entity_id


async def test_sensor(hass: HomeAssistant, loaded_entry: MockConfigEntry, tomtom: FakeTomTom) -> None:
    state = hass.states.get(sensor_id(hass, loaded_entry))
    assert state is not None
    assert float(state.state) == 18.5
    attrs = state.attributes
    assert attrs["unit_of_measurement"] == "min"
    assert attrs["device_class"] == "duration"
    assert attrs["attribution"] == "Powered by TomTom"
    assert attrs["duration"] == 18.5
    assert attrs["distance"] == 14.0
    assert attrs["route"] == "I-35; SR-71"
    assert attrs["origin"] == "30.2747,-97.7404"
    assert attrs["destination"] == "30.1975,-97.6664"
    assert attrs["traffic_delay"] == 2.0
    assert attrs["duration_without_traffic"] == 16.5
    assert attrs["routes_found"] == 3
    assert "I-35" in attrs["street_names"]
    query = tomtom.route_calls()[0][2]
    assert query["traffic"] == "true"
    assert query["travelMode"] == "car"
    assert query["maxAlternatives"] == "2"
    assert "departAt" not in query


async def test_options_reach_tomtom(hass: HomeAssistant, config_entry: MockConfigEntry, tomtom: FakeTomTom) -> None:
    hass.config_entries.async_update_entry(
        config_entry,
        options={
            **DEFAULT_OPTIONS,
            CONF_REALTIME: False,
            CONF_VEHICLE_TYPE: "motorcycle",
            CONF_UNITS: "imperial",
            CONF_AVOID_TOLL_ROADS: True,
            CONF_AVOID_FERRIES: True,
            CONF_AVOID_SUBSCRIPTION_ROADS: True,
            CONF_EXCL_FILTER: ["I-35"],
            CONF_TIME_DELTA: {"minutes": 30},
        },
    )
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    state = hass.states.get(sensor_id(hass, config_entry))
    assert float(state.state) == 21.0  # the first route goes by I-35: excluded
    assert round(state.attributes["distance"], 2) == 9.94
    _, url, query, body = tomtom.route_calls()[0]
    assert query["traffic"] == "false"
    assert query["travelMode"] == "motorcycle"
    assert "departAt" in query
    assert "avoid=tollRoads" in url and "avoid=ferries" in url
    assert "CHE" in body["avoidVignette"]


async def test_negative_time_delta(hass: HomeAssistant, config_entry: MockConfigEntry, tomtom: FakeTomTom) -> None:
    hass.config_entries.async_update_entry(config_entry, options={**DEFAULT_OPTIONS, CONF_TIME_DELTA: {"minutes": -30}})
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    query = tomtom.route_calls()[0][2]
    assert query["traffic"] == "false"
    assert "departAt" in query


async def test_no_route_matches(hass: HomeAssistant, config_entry: MockConfigEntry, tomtom: FakeTomTom) -> None:
    hass.config_entries.async_update_entry(config_entry, options={**DEFAULT_OPTIONS, CONF_INCL_FILTER: ["Nowhere Rd"]})
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    state = hass.states.get(sensor_id(hass, config_entry))
    assert state.state == "unknown"
    assert state.attributes["route"] is None


async def test_no_route_found(hass: HomeAssistant, config_entry: MockConfigEntry, tomtom: FakeTomTom) -> None:
    tomtom.route_status = 400
    tomtom.route_body = '{"detailedError": {"code": "NO_ROUTE_FOUND", "message": "No route"}}'
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(sensor_id(hass, config_entry)).state == "unknown"


async def test_address_and_entity(
    hass: HomeAssistant, config_entry: MockConfigEntry, tomtom: FakeTomTom
) -> None:
    hass.states.async_set("person.someone", "away", {"latitude": 30.2, "longitude": -97.7})
    hass.config_entries.async_update_entry(
        config_entry, data={**config_entry.data, CONF_ORIGIN: ADDRESS, CONF_DESTINATION: "person.someone"}
    )
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    state = hass.states.get(sensor_id(hass, config_entry))
    assert state.attributes["origin"] == "30.27472,-97.74037"
    assert state.attributes["destination"] == "30.2,-97.7"
    geocode = [c for c in tomtom.calls if c[0] == "geocode"]
    assert len(geocode) == 1
    assert geocode[0][2]["countrySet"] == "US"
    # The address is remembered: the next update does not search it again.
    await config_entry.runtime_data.async_refresh()
    assert len([c for c in tomtom.calls if c[0] == "geocode"]) == 1


async def test_unknown_place_retries(hass: HomeAssistant, config_entry: MockConfigEntry, tomtom: FakeTomTom) -> None:
    tomtom.geocode_results = []
    hass.config_entries.async_update_entry(config_entry, data={**config_entry.data, CONF_ORIGIN: "Nowhere at all"})
    await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_bad_key_starts_reauth(hass: HomeAssistant, config_entry: MockConfigEntry, tomtom: FakeTomTom) -> None:
    tomtom.route_status = 403
    tomtom.route_body = "<h1>Developer Inactive</h1>"
    await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    assert any(flow["context"]["source"] == "reauth" for flow in hass.config_entries.flow.async_progress())


async def test_quota_and_errors(hass: HomeAssistant, config_entry: MockConfigEntry, tomtom: FakeTomTom) -> None:
    tomtom.route_status = 403
    tomtom.route_body = '{"error": {"description": "Developer Over Qps"}}'
    await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY
    tomtom.route_status = 500
    tomtom.route_body = "oops"
    await hass.config_entries.async_reload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY
    tomtom.route_status = 200
    tomtom.exception = TimeoutError()
    await hass.config_entries.async_reload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_refresh_and_unload(
    hass: HomeAssistant, loaded_entry: MockConfigEntry, tomtom: FakeTomTom, freezer: FrozenDateTimeFactory
) -> None:
    await async_setup_component(hass, "homeassistant", {})
    await hass.async_block_till_done()
    calls = len(tomtom.route_calls())
    entity_id = sensor_id(hass, loaded_entry)
    await hass.services.async_call("homeassistant", "update_entity", {"entity_id": entity_id}, blocking=True)
    assert len(tomtom.route_calls()) > calls
    calls = len(tomtom.route_calls())
    freezer.tick(timedelta(minutes=6))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(tomtom.route_calls()) > calls
    assert await hass.config_entries.async_unload(loaded_entry.entry_id)
    assert loaded_entry.state is ConfigEntryState.NOT_LOADED


def test_polling_interval() -> None:
    assert polling_interval(0, 20000) == timedelta(minutes=5)
    assert polling_interval(2, 20000) == timedelta(minutes=5)
    assert polling_interval(3, 20000) == timedelta(minutes=8)
    assert polling_interval(4, 20000) == timedelta(minutes=10)
    assert polling_interval(8, 20000) == timedelta(minutes=20)
    assert polling_interval(1, 0) == timedelta(minutes=5)


async def test_many_routes_share_a_key(hass: HomeAssistant, tomtom: FakeTomTom) -> None:
    entries = []
    for index in range(3):
        entry = MockConfigEntry(
            domain=DOMAIN,
            title=f"Route {index}",
            data={CONF_NAME: f"Route {index}", CONF_ORIGIN: "30.1,-97.1", CONF_DESTINATION: "30.2,-97.2",
                  CONF_REGION: "us", CONF_API_KEY: KEY},
            options={**DEFAULT_OPTIONS, CONF_MONTHLY_QUOTA: 1000},
        )
        entry.add_to_hass(hass)
        entries.append(entry)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    coordinator = entries[0].runtime_data
    assert coordinator.update_interval == polling_interval(3, 1000)
    assert ir.async_get(hass).async_get_issue(DOMAIN, "too_many_polling_routes") is not None
    for entry in entries[1:]:
        assert await hass.config_entries.async_unload(entry.entry_id)
    assert coordinator.update_interval == polling_interval(1, 1000)
    assert ir.async_get(hass).async_get_issue(DOMAIN, "too_many_polling_routes") is None


async def test_diagnostics(hass: HomeAssistant, hass_client, loaded_entry: MockConfigEntry) -> None:
    diag = await get_diagnostics_for_config_entry(hass, hass_client, loaded_entry)
    text = str(diag)
    assert KEY not in text
    assert "30.2747" not in text
    assert diag["data"][CONF_API_KEY] == "**REDACTED**"
    assert diag["coordinator_data"]["duration"] == 18.5
    assert diag["update_interval_minutes"] == 5


async def test_take_over_waze(hass: HomeAssistant, tomtom: FakeTomTom, entry_data) -> None:
    registry = er.async_get(hass)
    mock_integration(hass, MockModule("waze_travel_time"))  # the real one needs pywaze, not in the test harness
    waze = MockConfigEntry(domain="waze_travel_time", title="Commute", data={})
    waze.add_to_hass(hass)
    old = registry.async_get_or_create(
        "sensor", "waze_travel_time", waze.entry_id, config_entry=waze, suggested_object_id="commute_time"
    )
    registry.async_update_entity(old.entity_id, name="My commute", icon="mdi:road", labels={"travel"})
    entry = MockConfigEntry(
        domain=DOMAIN, title="Commute", data={**entry_data, "migrate_from": waze.entry_id}, options=dict(DEFAULT_OPTIONS)
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.config_entries.async_get_entry(waze.entry_id) is None
    assert "migrate_from" not in entry.data
    new = registry.async_get("sensor.commute_time")
    assert new is not None and new.platform == DOMAIN and new.config_entry_id == entry.entry_id
    assert new.name == "My commute" and new.icon == "mdi:road" and new.labels == {"travel"}
    assert float(hass.states.get("sensor.commute_time").state) == 18.5


async def test_take_over_waze_already_gone(hass: HomeAssistant, tomtom: FakeTomTom, entry_data) -> None:
    registry = er.async_get(hass)
    orphan = registry.async_get_or_create("sensor", "waze_travel_time", "gone", suggested_object_id="old_route")
    hidden = MockConfigEntry(domain=DOMAIN, title="x", data={**entry_data, "migrate_from": "gone"},
                             options=dict(DEFAULT_OPTIONS))
    hidden.add_to_hass(hass)
    # The orphan sensor has no config entry: nothing to take over, the flag is cleared.
    assert await hass.config_entries.async_setup(hidden.entry_id)
    await hass.async_block_till_done()
    assert "migrate_from" not in hidden.data
    assert registry.async_get(orphan.entity_id) is not None
