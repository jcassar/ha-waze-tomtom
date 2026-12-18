<!-- Copyright (c) 2026 Cassar & Son Industries L.L.C. SPDX-License-Identifier: GPL-3.0-or-later -->
# Installation

## 1. Download

In HACS: **⋮ > Custom repositories**, add `https://github.com/jcassar/ha-waze-tomtom` as an *Integration*,
then download **Waze-compatible Travel Time (TomTom)**. A first install needs no restart; an update with new Python code does.

By hand: copy `custom_components/waze_tomtom` into your configuration's `custom_components` folder and
restart Home Assistant.

## 2. The TomTom API key

1. Sign up at [developer.tomtom.com](https://developer.tomtom.com) (free, no credit card).
2. **Dashboard > Keys**: copy the key. It must include the **Routing API** and the **Search API** (the address
   search; the *Geocoding API* is not needed).
3. Optional, and recommended for a key that might leak: limit the key to your domains. TomTom then takes the key
   only from requests that name one of those domains, so type one of them as the route's **Allowed domain of the
   key**. TomTom matches the domain exactly: a key limited to `example.com` refuses `ha.example.com` unless
   `ha.example.com` or `*.example.com` is listed too.

The free plan gives about 20,000 routing requests a month (your key's limits are on TomTom's dashboard). Each
route reading is one request; an address is searched once a day, on the Search API's own allowance.

## 3. Add a route

**Settings > Devices & services > Add integration > Waze-compatible Travel Time (TomTom).**

- **Name**: the sensor's name.
- **Origin**, **Destination**: an address or a place's name, `latitude,longitude`, a zone's name (`Home`), or an
  entity (`person.someone`, `device_tracker.phone`, `zone.work`, a sensor whose state or attributes hold a
  location).
- **Region**: narrows the address search to the region's countries.
- **TomTom API key** and **Allowed domain of the key** (only for a key limited to domains). The next route
  suggests both.

When Waze Travel Time routes exist, the first screen offers to copy one, and to replace it (its sensor is taken
over, entity ID and history included, and the Waze entry removed): see
[Moving from Waze](../README.md#moving-from-waze-travel-time).

To change a route later, or its TomTom key or allowed domain: the entry's **⋮ > Reconfigure** (a new key or
domain goes to every route that shared the old key). To change its options: **Configure**.

[← Back to the README](../README.md)
