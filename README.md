<!-- Copyright (c) 2026 Cassar & Son Industries L.L.C. SPDX-License-Identifier: GPL-3.0-or-later -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/jcassar/ha-waze-tomtom/main/images/logo_wordmark_dark.png">
  <img alt="Waze-compatible Travel Time (TomTom) for Home Assistant" src="https://raw.githubusercontent.com/jcassar/ha-waze-tomtom/main/images/logo_wordmark.png">
</picture>

# Travel times with live traffic, the Waze way, on TomTom 🚗

Home Assistant's **Waze Travel Time** integration reads Waze's unofficial live-map service. Since late 2026 that
service refuses clients that are not a web browser, and its address search fails, so in North America many Waze
sensors are stuck on *"An error occurred while retrieving data from Waze"*.

This integration does everything Waze Travel Time does, with the same settings, the same sensor and attributes and
the same `get_travel_times` action, on **TomTom's official Routing API**: live traffic, route alternatives with
their street names, tolls, ferries and vignettes, car, taxi or motorcycle. It can copy your Waze routes, options
included, in a few clicks.

TomTom's free plan (no credit card) gives about 20,000 routing requests a month: two routes read every five
minutes, four every ten. Routes you only need now and then can be read on demand instead.

[![Latest release](https://img.shields.io/github/release/jcassar/ha-waze-tomtom.svg)](https://github.com/jcassar/ha-waze-tomtom/releases)
[![Validate](https://github.com/jcassar/ha-waze-tomtom/actions/workflows/validate.yaml/badge.svg)](https://github.com/jcassar/ha-waze-tomtom/actions/workflows/validate.yaml)
[![Tests](https://github.com/jcassar/ha-waze-tomtom/actions/workflows/tests.yaml/badge.svg)](https://github.com/jcassar/ha-waze-tomtom/actions/workflows/tests.yaml)
[![Home Assistant 2026.2 or newer](https://img.shields.io/badge/Home%20Assistant-2026.2%2B-41bdf5.svg)](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/installation.md)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue.svg)](https://github.com/jcassar/ha-waze-tomtom/blob/main/LICENSE)

## What you get

**⏱️ A travel time sensor per route.** Minutes from an origin to a destination, as driven now, with Waze's
attributes (`duration`, `distance`, `route`, `origin`, `destination`) and TomTom's extras: the traffic delay, the
time without traffic, departure and arrival times, and the route's street names (handy for the street filters).
[Devices and entities](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/entities.md)

**📍 Places as Waze takes them.** An address or a place's name, `latitude,longitude`, a zone's name, or an entity:
a person, a device tracker, a zone, a sensor with a location. Entities are followed as they move.

**🛣️ Waze's options.** Live or usual traffic, car, taxi or motorcycle, metric or imperial, avoid toll roads,
ferries or vignette roads, streets the route must or must not take, leave later (or the usual traffic at an
earlier time), and base coordinates for the address search.

**🔀 The `get_travel_times` action.** Every route between two places (up to three), with name, distance,
duration and street names, as a response for scripts and automations. Same fields as Waze's.
[Actions](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/actions.md)

**🔁 Moving from Waze.** Adding the integration offers to copy a Waze Travel Time route: its name, places,
region and options. Your Waze entries are left as they are until you delete them.
[Moving from Waze](#moving-from-waze-travel-time)

## Install

1. In HACS, add this repository as a custom repository (category *Integration*) and download **Waze-compatible Travel Time (TomTom)**.
   No restart is needed for a first install.
2. Get a free API key: sign up at [developer.tomtom.com](https://developer.tomtom.com), then **Dashboard > Keys**.
   The key needs the **Routing API** and the **Search API**.
3. **Settings > Devices & services > Add integration > Waze-compatible Travel Time (TomTom)**.

[Installation in detail](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/installation.md)

## Moving from Waze Travel Time

1. Add **Waze-compatible Travel Time (TomTom)**. When Waze Travel Time routes exist, it asks: **New route** or **Copy a Waze Travel
   Time route**. Pick the Waze route; its name, origin, destination and region are filled in, and its options
   (realtime, vehicle, units, tolls, ferries, vignettes, street filters, time delta, base coordinates) are copied.
2. Paste your TomTom key (the next routes suggest the same key) and **Submit**. Repeat for each Waze route.
3. Point your dashboards and automations at the new sensors, or give a new sensor the Waze sensor's entity ID:
   delete the Waze entry first, then rename the new sensor's entity ID in its settings. History stays with the ID.
4. Actions: `waze_travel_time.get_travel_times` becomes `waze_tomtom.get_travel_times` with the same
   fields and the same `routes` response; `region` is optional.
5. Delete the Waze Travel Time entries once the new sensors work.

### Every Waze Travel Time feature, on TomTom

| Waze Travel Time | Waze-compatible Travel Time (TomTom) |
|---|---|
| Config flow: name, origin, destination, region; reconfigure | ✅ Same fields; plus the API key. The region narrows the address search to its countries (US; US, CA, MX; Europe; IL; AU) |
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

## Documentation

- [Installation and the API key](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/installation.md)
- [Devices, entities, options, how often routes are read](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/entities.md)
- [The get_travel_times action, with examples](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/actions.md)
- [Troubleshooting](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/troubleshooting.md)
- [Development](https://github.com/jcassar/ha-waze-tomtom/blob/main/docs/development.md)

## Privacy

Your origin and destination go to TomTom with each request, as they went to Waze. Diagnostics leave out the key,
the route's name, its places and its street filters. Nothing else leaves Home Assistant.

TomTom and the TomTom logo are trademarks of TomTom N.V.; Waze is a trademark of Google LLC. This integration is
not made, endorsed or supported by either.

## License

GPL-3.0-or-later. Copyright © 2026 Cassar & Son Industries L.L.C.
