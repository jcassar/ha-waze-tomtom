<!-- Copyright (c) 2026 Cassar & Son Industries L.L.C. SPDX-License-Identifier: GPL-3.0-or-later -->
# Actions

## waze_tomtom.get_travel_times

Every route between two places, as a response. The fields are Waze Travel Time's:

| Field | |
|---|---|
| `origin`, `destination` | Required. Address, coordinates, zone name or entity, as for a route |
| `region` | `us` (default), `na`, `eu`, `il`, `au`: narrows the address search |
| `units` | `metric` (default) or `imperial` |
| `vehicle_type` | `car` (default), `taxi`, `motorcycle` |
| `realtime` | Live traffic (default off: the usual traffic, as with Waze) |
| `avoid_toll_roads`, `avoid_ferries`, `avoid_subscription_roads` | |
| `incl_filter`, `excl_filter` | Lists of exact street names |
| `time_delta` | Leave this long from now (`{hours: 0, minutes: 30}`) |
| `base_coordinates` | `{latitude: …, longitude: …}` for the address search (default: Home Assistant's home) |
| `config_entry_id` | The route whose API key to use (default: the first route set up) |

```yaml
action: waze_tomtom.get_travel_times
data:
  origin: person.someone
  destination: zone.work
  units: imperial
  realtime: true
response_variable: travel
```

Response:

```yaml
routes:
  - name: I-35 S; TX-71 E
    distance: 12.5
    duration: 17.7
    street_names: [Congress Ave, I-35 S, TX-71 E, Presidential Blvd]
    traffic_delay: 0.0
    no_traffic_duration: 16.9
    departure_time: "2026-12-17T07:30:00-06:00"
    arrival_time: "2026-12-17T07:47:42-06:00"
```

### Example: tell me the fastest way to work

```yaml
sequence:
  - action: waze_tomtom.get_travel_times
    data:
      origin: zone.home
      destination: zone.work
      units: imperial
      realtime: true
    response_variable: travel
  - action: notify.notify
    data:
      message: >
        {% set r = travel.routes[0] %}
        {{ r.duration | round }} min by {{ r.name }} ({{ r.distance | round(1) }} mi)
```

## homeassistant.update_entity

Reads a route now: `action: homeassistant.update_entity` with the sensor as target.

[← Back to the README](../README.md)
