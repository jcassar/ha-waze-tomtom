<!-- Copyright (c) 2026 Cassar & Son Industries L.L.C. SPDX-License-Identifier: GPL-3.0-or-later -->
# Troubleshooting

| Message | What to do |
|---|---|
| *TomTom refused this API key* | Copy the key again from **Dashboard > Keys**; check that it includes the Routing API and the Search API. A route whose key is refused asks for a new one (re-authenticate); the new key goes to every route that used the old one. |
| *TomTom refused this domain for the key* | The key is limited to domains: type one of them exactly (`example.com`, not `ha.example.com` unless listed). |
| *The TomTom API key has used up its requests* | The free plan's routing requests for the month are used (about 20,000). Fewer routes, polling off for some (update them from an automation only when needed), or a paid plan. |
| *Unable to determine origin or destination* | The entity is missing or has no location, or TomTom found no place for the address. Try coordinates. |
| Sensor *unknown*, log *No routes matched your filters* | The street filters exclude every route: compare them with the `street_names` attribute. |

Diagnostics: the entry's **⋮ > Download diagnostics** (the key, places and filters are left out). Debug log:
**⋮ > Enable debug logging**.

[← Back to the README](../README.md)

## "Cannot migrate history … because the new entity_id is already in use"

Logged once per route by **Replace the Waze route**, and harmless. The new sensor starts under a name of its own,
then takes over the Waze sensor's entity ID, whose history and statistics are already there and carry on. Only the
new sensor's first seconds, under its first name, are left behind.
