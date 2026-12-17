<!-- Copyright (c) 2026 Cassar & Son Industries L.L.C. SPDX-License-Identifier: GPL-3.0-or-later -->
# Devices and entities

All routes sit on one service device, **TomTom**. Each route has one sensor.

## The travel time sensor

State: the minutes the best route takes now (or at the chosen departure), with live traffic unless *Realtime* is
off. Unknown when no route passes the street filters.

| Attribute | |
|---|---|
| `duration` | Minutes, the state |
| `distance` | Kilometres, or miles with imperial units |
| `route` | The route's two longest roads, e.g. `I-35 S; TX-71 E` |
| `origin`, `destination` | The places as coordinates (`lat,lon`) |
| `traffic_delay` | Minutes lost to traffic |
| `duration_without_traffic` | Minutes on empty roads |
| `departure_time`, `arrival_time` | ISO times |
| `routes_found` | Routes that passed the filters (up to three) |
| `street_names` | The route's roads and street names, the names the filters compare with (not kept in history) |

## Options

**Configure** on the route's entry. Changes take effect at once.

| Option | |
|---|---|
| Exact street name which must be part of the selected route | The first route taking one of these is chosen |
| Exact street name which must NOT be part of the selected route | Routes taking one of these are skipped |
| Realtime travel time? | Off: the usual traffic for the time of day |
| Vehicle type | Car, taxi, motorcycle |
| Units | Metric or imperial |
| Avoid toll roads?, Avoid ferries?, Avoid roads needing a vignette / subscription? | |
| Time delta | Leave this long from now; negative: the usual traffic at that time of day |
| Base coordinates | When an address matches several places, the nearest one is taken |
| API key's routing requests a month | About 20,000 on TomTom's free plan (see your key on TomTom's dashboard); raise it for a paid plan |

Street names are compared exactly, as TomTom writes them: copy them from the `street_names` attribute.

## How often

A route is read every five minutes at most. Routes that share a key share its routing requests a month, less a
tenth kept for the action and manual refreshes, spread over a 31-day month. With TomTom's free 20,000 a month: one
or two routes every 5 minutes, three every 8, four every 10, eight every 20. When a key cannot read all its routes
once an hour (more than 24 routes on the free plan), a repair issue says so. Address searches use TomTom's Search
API, counted apart, and only once a day per address.

To read a route only when needed: the entry's **⋮ > System options**, turn off polling, and call
`homeassistant.update_entity` on its sensor from an automation (before you leave in the morning, say).

[← Back to the README](../README.md)
