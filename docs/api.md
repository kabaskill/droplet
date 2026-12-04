# API

The local API is `http://127.0.0.1:15000`. Interactive documentation is at `/api/docs`; `/api/openapi.json` describes the running routes. Environmental reads are public. Saved places and `/api/auth/me` require a session when `AUTH_MODE=better-auth`.

```mermaid
flowchart LR
    Client[Client] --> Public[Public reads]
    Client --> Private[Authenticated reads and writes]
    Public --> Discovery[Place search and map]
    Public --> Observations[Stations, history and assessments]
    Private --> Identity[Current account]
    Private --> Saves[Saved and default places]
```

## Observation endpoints

All paths below start with `/api/v1`.

- `GET /sources`: provider attribution, datasets and latest run/check information.
- `GET /metrics`: supported metric IDs, units and aggregation meanings.
- `GET /stations`: filter by source, metric, active status or geographic radius; offset pagination.
- `GET /stations/{station_id}`: one station and its metadata.
- `GET /observations`: current observation revisions with cursor pagination. Filters include station, metric, source, resolution, time and geography. Order defaults to descending.
- `GET /trends`: daily minima, maxima and counts for one station/metric/resolution. Complete hourly rainfall days also have a total. Days and buckets use UTC.
- `GET /coverage`: stored first/last dates and import-window status for a station, optionally filtered by metric.
- `GET /assessments`: current eligibility, daily/weekly changes and eligible seasonal/record comparisons. Requires station, metric and resolution.

Metric IDs are `water_level`, `discharge`, `precipitation`, `temperature`, `pm25`, `pm10`, `no2` and `o3`. Resolutions are `instant`, `hourly` and `rolling_24h`; the metric must support the requested resolution. Assessments use `instant` for rivers, `hourly` for temperature/pollutants, and `hourly` or `rolling_24h` for precipitation.

## Examples

These IDs are examples; query the station catalogue to find available records.

```sh
base='http://127.0.0.1:15000/api/v1'
curl "$base/metrics"
curl "$base/stations?metric=temperature&limit=10"
curl "$base/observations?station=dwd:03379&metric=temperature&resolution=hourly&limit=10"
curl "$base/trends?station=dwd:03379&metric=precipitation&resolution=hourly"
curl "$base/coverage?station=dwd:03379&metric=precipitation"
curl "$base/assessments?station=dwd:03379&metric=temperature&resolution=hourly"
```

## Limits

- Page size: 1–200. Station/coverage offsets: 0–10,000. Follow returned `next_offset` or `next_cursor`; null means the last page.
- Geographic filters require latitude, longitude and radius together. Radius: more than zero and at most 300 km.
- Observation ranges: at most 366 days with a station, otherwise 31 days; default seven days.
- Trend ranges: at most 366 days; default 30 days.
- Coverage ranges: at most 3,660 days; default 366 days. First/last dates therefore describe that query range, not necessarily the entire database.
- Time parameters require an offset. Supply `start` before `end`. Missing end defaults to now.
- Bounded data queries set a five-second database statement timeout.

No history does not mean a measured zero. First/last coverage dates do not prove continuous data. A withdrawn observation has a null value. Trend buckets split when gauge datum or station-location metadata differs.

## Discovery and account routes

- `GET /api/discovery/map/stations?bbox=west,south,east,north&topic=all`: active stations and stored readings within a valid WGS84 rectangle. Up to 1,000 stations, with `truncated` when more exist; topic filtering happens before the limit. Results interleave providers so a dense weather catalogue cannot hide every river or air station. No provider requests.
- `GET /api/discovery/map/places?bbox=west,south,east,north&zoom=5`: up to 200 active places in the visible bounds, ordered by population. Canonical municipality labels are selected independently of viewport/zoom; smaller districts remain searchable. An optional `topic` adds bounded, cached city status summaries. `truncated` means zooming can reveal more. Bounds must be finite, ordered WGS84 coordinates; queries have a five-second timeout.
- `GET /api/discovery/search?q=...`: local place search; 2–100 characters, up to 12 results.
- `GET /api/discovery/locations/{place_id}?topic=all`: place, stations, topic selection and boundary. A single topic is also supported; `metadata=1` returns the place only.
- `GET /api/discovery/stations/{station_id}`: active discovery station and readings.
- `GET /api/discovery/stations/{station_id}/air-history`: bounded compatibility air history, not a substitute for the general observation API.
- `GET /api/discovery/basemap.pmtiles`: map archive with HTTP range support.
- `GET /api/auth/config`: runtime auth mode, same-origin auth path and email capability flag.
- `GET /api/auth/me`: current authenticated account.
- `GET /api/water/places`: the current user's saved places.
- `PUT /api/water/places/{place_id}`: save a place; `{"isDefault":true}` also makes it the default. False unpins it. An empty body object preserves an existing default state.
- `DELETE /api/water/places/{place_id}`: remove the user's save.

The saved-place response keeps the field name `regionId` for compatibility. Only place IDs accepted by the route can be newly saved; legacy entries can still be removed.

Errors contain `code` and `error`, with `issues` for validation failures. Typical statuses are 400/422 for invalid requests, 401 for missing/invalid authentication, 404 for unknown entities and 503 for unavailable data. Private account/save responses use `private, no-store` and vary by Authorization.

`GET /healthz` checks the API process. `GET /readyz` checks PostgreSQL, PostGIS and required migration columns. Neither proves providers are fresh.

Account/session and administrator endpoints are served by Better Auth under `/auth`, not by FastAPI. `/auth/get-session`, `/auth/token`, email registration/sign-in and `/auth/admin/*` have independent session/CSRF/role checks; see [sign-in](sign-in.md).

## Generated frontend types

The generator exports `/api/v1` contracts; discovery and saved-place clients have separate TypeScript types.

```sh
PYTHONPATH=. .venv/bin/python scripts/generate_openapi.py > /tmp/droplet-openapi.json
(cd frontend && bun run api:types /tmp/droplet-openapi.json)
```

Source: [platform routes](../backend/api/platform_routes.py), [discovery routes](../backend/api/discovery_routes.py), [saved places](../backend/api/water_routes.py).
