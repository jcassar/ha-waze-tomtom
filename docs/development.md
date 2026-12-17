<!-- Copyright (c) 2026 Cassar & Son Industries L.L.C. SPDX-License-Identifier: GPL-3.0-or-later -->
# Development

```bash
python -m venv .venv
.venv/bin/pip install -r requirements_test.txt
.venv/bin/pytest --cov
```

The tests use `pytest-homeassistant-custom-component` against a made-up TomTom (`tests/conftest.py`,
`FakeTomTom`). Nothing in it is real. GitHub Actions runs them on every push, on the oldest Home Assistant this
integration supports and on the newest, with `hassfest` and the HACS validation.

## How it works

- `api.py` calls TomTom with the key in the query string, and a `Referer` of the allowed domain when set:
  `GET /search/2/search/{query}.json` (fuzzy search, limit 1, `lat`/`lon` bias, `countrySet`) and
  `/routing/1/calculateRoute/{lat,lon}:{lat,lon}/json` with `maxAlternatives=2`, `traffic`, `travelMode`,
  `avoid`, `departAt`, `instructionsType=text`, `computeTravelTimeFor=all` (a POST with `avoidVignette` in the
  body when avoiding vignettes; TomTom refuses an empty body, so GET otherwise). The text instructions give each
  road's name and numbers and where it starts, hence the street names and the route's name.
- `travel.py` resolves places as Waze does (`homeassistant.helpers.location.find_coordinates`, then TomTom's
  search, cached a day) and applies Waze's street filters and units.
- `coordinator.py` reads a route; it spreads each key's monthly requests over the routes using it.
- `config_flow.py`: new route, copy from Waze, reconfigure, re-authenticate, options.
- `tools/gen_logo.py` draws the icon and the README's banners.

[← Back to the README](../README.md)
