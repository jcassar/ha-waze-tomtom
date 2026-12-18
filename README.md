<!-- Copyright (c) 2026 Cassar & Son Industries L.L.C. SPDX-License-Identifier: GPL-3.0-or-later -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jcassar/ha-waze-tomtom/main/images/logo_wordmark_dark.png">
  <img alt="Waze-compatible Travel Time (TomTom) for Home Assistant" src="https://raw.githubusercontent.com/jcassar/ha-waze-tomtom/main/images/logo_wordmark.png">
</picture>

# How long to get there, in Home Assistant 🚗

Your Waze Travel Time sensors told Home Assistant how long the drive to work, school or the airport takes right
now. This does the same on TomTom's official Routing API: same settings, same sensor, same attributes, same
`get_travel_times` action, with live traffic, route alternatives and their street names. It even takes over your
Waze sensors, history included.

A free TomTom key, no YAML.

[![Latest release](https://img.shields.io/github/release/jcassar/ha-waze-tomtom.svg)](https://github.com/jcassar/ha-waze-tomtom/releases)
[![Validate](https://github.com/jcassar/ha-waze-tomtom/actions/workflows/validate.yaml/badge.svg)](https://github.com/jcassar/ha-waze-tomtom/actions/workflows/validate.yaml)
[![Tests](https://github.com/jcassar/ha-waze-tomtom/actions/workflows/tests.yaml/badge.svg)](https://github.com/jcassar/ha-waze-tomtom/actions/workflows/tests.yaml)
[![Home Assistant 2026.2 or newer](https://img.shields.io/badge/Home%20Assistant-2026.2%2B-41bdf5.svg)](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/installation.md)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue.svg)](https://github.com/jcassar/ha-waze-tomtom/blob/main/LICENSE)

## Sound familiar?

- Your Waze Travel Time sensors say *"An error occurred while retrieving data from Waze"*, and have for weeks.
  Waze's live-map service, which the integration reads unofficially, now refuses anything that isn't a browser.
- The "leave now" notification, the commute card on the hallway tablet and the "running late" text all went quiet.
- You don't want to rebuild every dashboard and automation around a different integration with different names.

## What you get

**⏱️ A travel time sensor per route.** Minutes from an origin to a destination, as driven now, with Waze's
attributes (`duration`, `distance`, `route`, `origin`, `destination`) and more: the traffic delay, the time without
traffic, the arrival time, and the street names of the route.
[Devices and entities](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/entities.md)

**🔁 Your Waze routes, taken over.** Adding the integration offers to copy a Waze Travel Time route, options and
all. Tick **Replace the Waze route** and the new sensor takes over the Waze sensor's entity ID, name, icon, area and
labels: dashboards, automations, history and statistics carry on, and the Waze entry is removed.
[Moving from Waze](#moving-from-waze-travel-time)

**📍 Places as Waze takes them.** An address or a place's name, `latitude,longitude`, a zone's name, or an entity: a
person, a phone's device tracker, a zone, a sensor with a location. A route follows a moving phone.

**🛣️ Every Waze option.** Live or usual traffic; car, taxi or motorcycle; miles or kilometres; avoid toll roads,
ferries and vignette roads; streets the route must or must not take; leave later; and where to look for addresses.

**🔀 Every route, on demand.** The `waze_tomtom.get_travel_times` action returns up to three routes between any two
places, with their names, distances, durations and streets, for a morning briefing or a "which way today?" message.
[Actions](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/actions.md)

**📊 Within TomTom's free plan.** Routes are read every five minutes, less often when many share one key, so the
free plan's monthly requests last the month. Read a route only when you need it with `homeassistant.update_entity`.
[How often](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/entities.md#how-often)

## Everything it does

**Setting up a route** (Settings > Devices & services, one entry per route)
- Name, origin, destination and region (USA, North America, Europe, Israel, Australia), as with Waze.
- Origin and destination as an address or a place's name, as `latitude,longitude`, as a zone's friendly name, or as
  an entity ID: `person`, `device_tracker`, `zone`, or any sensor whose state or `latitude`/`longitude` attributes
  hold a location. Entities are resolved again at every update, so a route follows a moving phone.
- The route is checked when you submit it: both places are found and a route between them is computed.
- **Copy a Waze Travel Time route**: name, places, region and every option, in one step; optionally **replace**
  it: the new sensor takes over the Waze sensor's entity ID, name, icon, area, labels and aliases (history and
  statistics carry on), and the Waze entry is removed.
- TomTom API key, suggested again for the next routes; an **allowed domain** for keys limited to domains.
- **Reconfigure** (change name, places, region, the key and its allowed domain) and **re-authenticate** (a refused
  key asks for a new one). A changed key or domain goes to every route that used the old key.

**Options** (Configure, applied at once)
- Realtime travel time (live traffic) or usual traffic (TomTom's historic speeds).
- Vehicle type: car, taxi, motorcycle.
- Units: metric or imperial (default: Home Assistant's unit system).
- Avoid toll roads; avoid ferries; avoid roads needing a vignette / subscription.
- Streets to include: the first route taking one of them is chosen. Streets to exclude: routes taking one of them
  are skipped. Exact names, as listed in the sensor's `street_names` attribute.
- Time delta: leave later, with predicted traffic (negative: the usual traffic at that time of day).
- Base coordinates: when an address matches several places, the nearest is taken (default: home).
- The key's routing requests a month, so polling stays within your TomTom plan.

**The sensor** (one per route, on the *TomTom* service device)
- State: minutes, device class *duration*, state class *measurement*, shown without decimals; *unknown* when no
  route passes the filters.
- Waze's attributes: `duration`, `distance` (km or mi), `route` (its main roads), `origin`, `destination`.
- TomTom's extras: `traffic_delay`, `duration_without_traffic`, `departure_time`, `arrival_time`,
  `routes_found`, `street_names` (kept out of the history database).
- Attribution *Powered by TomTom*.

**Updates**
- Every 5 minutes, stretched when many routes share one key's monthly requests; a repair issue when a key cannot
  read its routes once an hour.
- `homeassistant.update_entity` reads a route on demand; automatic polling can be turned off per route
  (System options).
- An address is searched once a day, not at every update. One request at a time, half a second apart.

**The `waze_tomtom.get_travel_times` action**
- Waze's fields: origin, destination, region, units, vehicle type, realtime, avoid toll roads / ferries /
  subscription roads, streets to include / exclude, time delta, base coordinates; plus the route whose key to use.
- Response: `routes`, up to three, each with `name`, `distance`, `duration`, `street_names`, and TomTom's
  `traffic_delay`, `no_traffic_duration`, `departure_time`, `arrival_time`.

**Housekeeping**
- Diagnostics without the key, the route's name, its places or street filters.
- Clear messages for a refused key, a refused domain, used-up requests, an unknown place, no route, no connection.
- English translations; icons for the sensor and the action; brand icon.

## Moving from Waze Travel Time

1. Add **Waze-compatible Travel Time (TomTom)**. When Waze Travel Time routes exist, it asks: **New route** or
   **Copy a Waze Travel Time route**.
2. Pick the Waze route. Leave **Replace the Waze route** ticked to take over its sensor (entity ID, name, icon,
   area, labels, history) and remove the Waze entry; untick it to keep both side by side.
3. Check the filled-in name, places and region, paste your TomTom key (the next routes suggest it) and
   **Submit**. Repeat for each Waze route.
4. Actions: `waze_travel_time.get_travel_times` becomes `waze_tomtom.get_travel_times`, with the same fields and
   the same `routes` response.

### Every Waze Travel Time feature, on TomTom

| Waze Travel Time | Waze-compatible Travel Time (TomTom) |
|---|---|
| Config flow: name, origin, destination, region; reconfigure | ✅ Same fields; plus the API key and its allowed domain, in both. The region narrows the address search to its countries (US; US, CA, MX; Europe; IL; AU) |
| Origin and destination: address, coordinates, entity, zone name | ✅ Same (Home Assistant's own place lookup), addresses through TomTom's search, remembered for a day |
| Realtime travel time | ✅ Live traffic; off: TomTom's historic speeds (Waze's "statistical") |
| Vehicle type: car, taxi, motorcycle | ✅ TomTom's travel modes car, taxi, motorcycle. *Approximation*: in North America TomTom routes taxis and motorcycles much like cars, as Waze did |
| Units: metric, imperial (default from Home Assistant's) | ✅ Same |
| Avoid toll roads, ferries | ✅ TomTom's `avoid=tollRoads`, `avoid=ferries` |
| Avoid subscription roads (vignettes) | ✅ TomTom's `avoidVignette`, for every vignette country (AT, BG, CH, CZ, HU, MD, RO, SK, SI) |
| Include / exclude street filters (exact names) | ✅ Same rules, on TomTom's road names and numbers (`I-35 S`, `TX-71`); the `street_names` attribute lists them |
| Time delta (may be negative) | ✅ Leave later: TomTom's departure time with predicted traffic. *Approximation* for a negative delta: TomTom cannot route in the past, so it uses the usual traffic at that time of day |
| Base coordinates for the address search | ✅ Same; default Home Assistant's home |
| Sensor: minutes, duration device class, attributes duration, distance, route, origin, destination | ✅ Same, plus traffic delay, time without traffic, departure, arrival, routes found, street names |
| Route name | ✅ Built from the route's two longest roads (`I-35 S; TX-71 E`), as Waze names routes by their main roads |
| Polling every 5 minutes, stretched for many routes, repair issue | ✅ Same, on each key's monthly requests (about 20,000 free); the issue when a key cannot read its routes once an hour |
| `homeassistant.update_entity`, disable polling | ✅ Same |
| `get_travel_times` action with the `routes` response | ✅ Same fields and response, plus `config_entry_id` to pick the key |
| Diagnostics without the places and filters | ✅ Same, without the key too |
| Translations, exception messages | ✅ English |

## Safe to try

- **Free and open source.** GPL-3.0 licensed. TomTom's free plan needs no credit card.
- **An official API.** TomTom's documented Routing and Search APIs, with your own key: no scraping, no pretending
  to be a browser.
- **Private.** Only the route's two places go to TomTom, as they went to Waze. The key never leaves Home
  Assistant; limit it to your domain on TomTom's dashboard if you like.
- **Easy to remove.** Delete the integration, and its device and entities go with it. Delete the key on TomTom's
  dashboard.

> **This is not part of the Home Assistant project, and it is not made by TomTom or Waze.** It is a community
> project, not made, endorsed or supported by either, and it comes as-is, without warranty. TomTom is a trademark of
> TomTom N.V. and Waze of Google LLC; the names are used only to say which service this works with and which
> integration it stands in for.

## Get it

You need Home Assistant 2026.2 or newer, and a free TomTom developer account.

[![Open this repository in the Marketplace of your Home Assistant.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jcassar&repository=ha-waze-tomtom&category=integration)

1. **Make a TomTom key**: sign up at [developer.tomtom.com](https://developer.tomtom.com), then **Dashboard → Keys**.
   The key needs the **Routing API** and the **Search API**.
2. **Install** Waze-compatible Travel Time (TomTom) from the Marketplace of your Home Assistant. No restart.
3. **Add the integration**: Settings → Devices & services → Add integration → **Waze-compatible Travel Time
   (TomTom)**. Copy a Waze route or set up a new one, and paste the key.

Done. Each route is in Settings → Devices & services → Waze-compatible Travel Time (TomTom). Everything is set in
Home Assistant's own forms, never in YAML:

- **Configure** (the route's cog): live traffic, vehicle, units, avoid toll roads, vignettes and ferries, the
  streets to take or avoid, leave later, where to look for addresses, and the monthly request budget.
- **Reconfigure** (the route's ⋮ menu): name, origin, destination, region, the TomTom key and its allowed domain.
  A new key or domain goes to every route that shared the old key.
- **A new key** is also asked for by itself when TomTom refuses the old one.

It has no dashboard card of its own: its sensors work in any card, such as an entities, tile or history card.
[Installation and setup, step by step](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/installation.md)

## More

- **Something not working?** The [troubleshooting page](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/troubleshooting.md)
  covers the usual suspects; for the rest, [open an issue](https://github.com/jcassar/ha-waze-tomtom/issues).
- **Documentation:** [entities and options](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/entities.md),
  [actions](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/actions.md),
  [installation](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/installation.md),
  [troubleshooting](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/troubleshooting.md).
- **Privacy:** the diagnostics download leaves out the key, the route's name, its places and its street filters.
- **Contributing:** start with the [development guide](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/development.md).
- **License:** Copyright (C) JP Cassar, Cassar & Son Industries L.L.C. This program is free software: you can
  redistribute it and/or modify it under the terms of the
  [GNU General Public License](https://github.com/jcassar/ha-waze-tomtom/blob/main/LICENSE) as published by the Free
  Software Foundation, either version 3 of the License, or (at your option) any later version. It is distributed
  in the hope that it will be useful, but WITHOUT ANY WARRANTY.
