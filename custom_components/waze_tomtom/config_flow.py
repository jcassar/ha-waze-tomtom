"""Config flow: a route (name, origin, destination, region) and a TomTom API key, typed or copied from a Waze Travel
Time entry. Options: Waze's options, plus the key's routing requests a month.

Copyright (c) 2026 Cassar & Son Industries L.L.C.
SPDX-License-Identifier: GPL-3.0-or-later
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    SOURCE_RECONFIGURE,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_API_KEY, CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME, CONF_REGION
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    DurationSelector,
    DurationSelectorConfig,
    LocationSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.util.unit_system import US_CUSTOMARY_SYSTEM

from .api import TomTomAuthError, TomTomClient, TomTomConnectionError, TomTomError, TomTomQuotaError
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
    CONF_MIGRATE_FROM,
    CONF_REFERER,
    CONF_REPLACE_WAZE,
    CONF_TIME_DELTA,
    CONF_UNITS,
    CONF_VEHICLE_TYPE,
    CONF_WAZE_ENTRY,
    DEFAULT_MONTHLY_QUOTA,
    DEFAULT_FILTER,
    DEFAULT_NAME,
    DEFAULT_OPTIONS,
    DEFAULT_REGION,
    DEFAULT_TIME_DELTA,
    DOMAIN,
    IMPERIAL_UNITS,
    LOGGER,
    REGIONS,
    UNITS,
    VEHICLE_TYPES,
    WAZE_DOMAIN,
)
from .travel import TravelTimeError, async_resolve_place, clean_filter

KEY_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
FILTER_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT, multiple=True))

OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_INCL_FILTER): FILTER_SELECTOR,
        vol.Optional(CONF_EXCL_FILTER): FILTER_SELECTOR,
        vol.Optional(CONF_REALTIME): BooleanSelector(),
        vol.Required(CONF_VEHICLE_TYPE): SelectSelector(
            SelectSelectorConfig(options=VEHICLE_TYPES, mode=SelectSelectorMode.DROPDOWN, translation_key=CONF_VEHICLE_TYPE)
        ),
        vol.Required(CONF_UNITS): SelectSelector(
            SelectSelectorConfig(options=UNITS, mode=SelectSelectorMode.DROPDOWN, translation_key=CONF_UNITS)
        ),
        vol.Optional(CONF_AVOID_TOLL_ROADS): BooleanSelector(),
        vol.Optional(CONF_AVOID_SUBSCRIPTION_ROADS): BooleanSelector(),
        vol.Optional(CONF_AVOID_FERRIES): BooleanSelector(),
        vol.Optional(CONF_TIME_DELTA): DurationSelector(DurationSelectorConfig(allow_negative=True)),
        vol.Optional(CONF_BASE_COORDINATES): LocationSelector(),
        vol.Required(CONF_MONTHLY_QUOTA): NumberSelector(
            NumberSelectorConfig(min=1000, max=100_000_000, step=1000, mode=NumberSelectorMode.BOX)
        ),
    }
)


def route_schema() -> vol.Schema:
    """The route form, with the key and its allowed domain (shown for setting up and for changing a route)."""
    fields: dict[Any, Any] = {
        vol.Required(CONF_NAME, default=DEFAULT_NAME): TextSelector(),
        vol.Required(CONF_ORIGIN): TextSelector(),
        vol.Required(CONF_DESTINATION): TextSelector(),
        vol.Required(CONF_REGION, default=DEFAULT_REGION): SelectSelector(
            SelectSelectorConfig(options=REGIONS, mode=SelectSelectorMode.DROPDOWN, translation_key=CONF_REGION)
        ),
    }
    fields[vol.Required(CONF_API_KEY)] = KEY_SELECTOR
    fields[vol.Optional(CONF_REFERER)] = TextSelector()
    return vol.Schema(fields)


def share_key(hass: HomeAssistant, entry: ConfigEntry, key: str, referer: str) -> None:
    """A changed key (or allowed domain) goes to every other route that used the entry's key: routes that share a
    key share its monthly requests, and a refused or replaced key is so for all of them."""
    old = entry.data.get(CONF_API_KEY)
    if (key, referer) == (old, entry.data.get(CONF_REFERER) or ""):
        return
    new = {CONF_API_KEY: key, CONF_REFERER: referer}
    for other in hass.config_entries.async_entries(DOMAIN):
        if other.entry_id != entry.entry_id and other.data.get(CONF_API_KEY) == old:
            hass.config_entries.async_update_entry(other, data={**other.data, **new})
            hass.config_entries.async_schedule_reload(other.entry_id)


def default_options(hass: HomeAssistant) -> dict[str, Any]:
    """Waze's defaults: imperial when Home Assistant is, the address search centred on home."""
    options = dict(DEFAULT_OPTIONS)
    if hass.config.units is US_CUSTOMARY_SYSTEM:
        options[CONF_UNITS] = IMPERIAL_UNITS
    options[CONF_BASE_COORDINATES] = {CONF_LATITUDE: hass.config.latitude, CONF_LONGITUDE: hass.config.longitude}
    return options


def options_from_waze(hass: HomeAssistant, waze: ConfigEntry) -> dict[str, Any]:
    """A Waze entry's options, as this integration keeps them (its street filters without empty names)."""
    options = default_options(hass)
    for key in (
        CONF_REALTIME,
        CONF_VEHICLE_TYPE,
        CONF_UNITS,
        CONF_AVOID_TOLL_ROADS,
        CONF_AVOID_SUBSCRIPTION_ROADS,
        CONF_AVOID_FERRIES,
        CONF_TIME_DELTA,
        CONF_BASE_COORDINATES,
    ):
        if waze.options.get(key) is not None:
            options[key] = waze.options[key]
    options[CONF_INCL_FILTER] = clean_filter(waze.options.get(CONF_INCL_FILTER))
    options[CONF_EXCL_FILTER] = clean_filter(waze.options.get(CONF_EXCL_FILTER))
    return options


async def validate_route(
    hass: HomeAssistant, data: Mapping[str, Any], key: str, referer: str | None = None
) -> dict[str, str]:
    """Errors (field -> strings.json key) after finding both places and a route between them; {} when it works."""
    client = TomTomClient(async_get_clientsession(hass), key, referer)
    region = str(data.get(CONF_REGION) or DEFAULT_REGION)
    base = (hass.config.latitude, hass.config.longitude)
    try:
        origin = await async_resolve_place(hass, client, data[CONF_ORIGIN], region=region, base_coordinates=base)
    except TravelTimeError:
        return {CONF_ORIGIN: "unknown_place"}
    except TomTomError as err:
        return _key_error(err)
    try:
        destination = await async_resolve_place(hass, client, data[CONF_DESTINATION], region=region, base_coordinates=base)
    except TravelTimeError:
        return {CONF_DESTINATION: "unknown_place"}
    except TomTomError as err:
        return _key_error(err)
    try:
        routes = await client.async_routes(origin.coordinates, destination.coordinates, alternatives=0)
    except TomTomError as err:
        return _key_error(err)
    except Exception:  # noqa: BLE001
        LOGGER.exception("Unexpected error checking the route")
        return {"base": "unknown"}
    return {} if routes else {"base": "no_route"}


def _key_error(err: TomTomError) -> dict[str, str]:
    if "invalidreferer" in str(err).lower().replace(" ", ""):
        return {CONF_REFERER: "invalid_referer"}
    if isinstance(err, TomTomAuthError):
        return {CONF_API_KEY: "invalid_auth"}
    if isinstance(err, TomTomQuotaError):
        return {"base": "quota_exceeded"}
    if isinstance(err, TomTomConnectionError):
        return {"base": "cannot_connect"}
    LOGGER.error("Error trying to validate entry: %s", err)
    return {"base": "cannot_connect"}


class TomTomTravelTimeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Sets up a route."""

    VERSION = 1

    def __init__(self) -> None:
        self._suggested: dict[str, Any] = {}
        self._options: dict[str, Any] | None = None
        self._migrate_from: str | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> TomTomTravelTimeOptionsFlow:
        """Waze's options and the monthly requests."""
        return TomTomTravelTimeOptionsFlow()

    def _known_key(self) -> dict[str, str]:
        """The key and domain of a route already set up, suggested for the next one; else Home Assistant's
        outside address as the domain."""
        for entry in self.hass.config_entries.async_entries(DOMAIN):
            if entry.data.get(CONF_API_KEY):
                return {CONF_API_KEY: str(entry.data[CONF_API_KEY]), CONF_REFERER: entry.data.get(CONF_REFERER) or ""}
        return {CONF_REFERER: self.hass.config.external_url or ""}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """A new route, or one copied from Waze Travel Time when there are some."""
        if self.hass.config_entries.async_entries(WAZE_DOMAIN):
            return self.async_show_menu(step_id="user", menu_options=["route", "waze"])
        return await self.async_step_route()

    async def async_step_waze(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Picks the Waze route to copy: its name, places, region and options."""
        wazes = self.hass.config_entries.async_entries(WAZE_DOMAIN)
        if user_input is not None:
            waze = next(entry for entry in wazes if entry.entry_id == user_input[CONF_WAZE_ENTRY])
            self._suggested = {
                CONF_NAME: waze.data.get(CONF_NAME) or waze.title,
                CONF_ORIGIN: waze.data.get(CONF_ORIGIN, ""),
                CONF_DESTINATION: waze.data.get(CONF_DESTINATION, ""),
                CONF_REGION: str(waze.data.get(CONF_REGION) or DEFAULT_REGION).lower(),
            }
            self._options = options_from_waze(self.hass, waze)
            self._migrate_from = waze.entry_id if user_input.get(CONF_REPLACE_WAZE, True) else None
            return await self.async_step_route()
        return self.async_show_form(
            step_id="waze",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_WAZE_ENTRY): SelectSelector(
                        SelectSelectorConfig(
                            options=[SelectOptionDict(value=e.entry_id, label=e.title) for e in wazes],
                            mode=SelectSelectorMode.LIST,
                        )
                    ),
                    vol.Optional(CONF_REPLACE_WAZE, default=True): BooleanSelector(),
                }
            ),
        )

    async def async_step_route(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The route and the key, checked by finding both places and a route between them."""
        reconfigure = self.source == SOURCE_RECONFIGURE
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**user_input, CONF_REGION: str(user_input[CONF_REGION]).lower()}
            data[CONF_API_KEY] = str(data[CONF_API_KEY]).strip()
            data[CONF_REFERER] = str(data.get(CONF_REFERER) or "").strip()
            errors = await validate_route(self.hass, data, data[CONF_API_KEY], data[CONF_REFERER])
            if not errors:
                if reconfigure:
                    entry = self._get_reconfigure_entry()
                    share_key(self.hass, entry, data[CONF_API_KEY], data[CONF_REFERER])
                    return self.async_update_reload_and_abort(entry, title=data[CONF_NAME], data=data)
                if self._migrate_from:
                    data[CONF_MIGRATE_FROM] = self._migrate_from
                return self.async_create_entry(
                    title=data[CONF_NAME], data=data, options=self._options or default_options(self.hass)
                )
            self._suggested = user_input
        elif reconfigure:
            self._suggested = dict(self._get_reconfigure_entry().data)
        suggested = dict(self._suggested)
        if not reconfigure and CONF_API_KEY not in suggested:
            suggested = {**self._known_key(), **suggested}
        return self.async_show_form(
            step_id="route",
            data_schema=self.add_suggested_values_to_schema(route_schema(), suggested),
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Changes the route's name, places, region, key or the key's allowed domain."""
        return await self.async_step_route()

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """TomTom refused the key."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """A new key, given to every route that used the refused one."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            key = str(user_input[CONF_API_KEY]).strip()
            referer = str(user_input.get(CONF_REFERER) or "").strip()
            errors = await validate_route(self.hass, entry.data, key, referer)
            if not errors:
                share_key(self.hass, entry, key, referer)
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_API_KEY: key, CONF_REFERER: referer}
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(CONF_API_KEY): KEY_SELECTOR, vol.Optional(CONF_REFERER): TextSelector()}),
                {CONF_REFERER: entry.data.get(CONF_REFERER) or ""},
            ),
            description_placeholders={"name": entry.title},
            errors=errors,
        )


class TomTomTravelTimeOptionsFlow(OptionsFlowWithReload):
    """Waze's options, and the key's routing requests a month."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """One form."""
        if user_input is not None:
            user_input[CONF_INCL_FILTER] = clean_filter(user_input.get(CONF_INCL_FILTER)) or DEFAULT_FILTER
            user_input[CONF_EXCL_FILTER] = clean_filter(user_input.get(CONF_EXCL_FILTER)) or DEFAULT_FILTER
            if user_input.get(CONF_TIME_DELTA) is None:
                user_input[CONF_TIME_DELTA] = DEFAULT_TIME_DELTA
            user_input[CONF_MONTHLY_QUOTA] = int(user_input.get(CONF_MONTHLY_QUOTA) or DEFAULT_MONTHLY_QUOTA)
            for key in (CONF_REALTIME, CONF_AVOID_TOLL_ROADS, CONF_AVOID_SUBSCRIPTION_ROADS, CONF_AVOID_FERRIES):
                user_input.setdefault(key, False)
            return self.async_create_entry(data=user_input)
        current = {**DEFAULT_OPTIONS, **self.config_entry.options}
        return self.async_show_form(
            step_id="init", data_schema=self.add_suggested_values_to_schema(OPTIONS_SCHEMA, current)
        )
