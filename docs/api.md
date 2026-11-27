# Droplet environmental data API

Swagger UI is at `/api/docs`. Download OpenAPI JSON from `/api/openapi.json`. Public environmental data uses `/api/v1`. Account and saved-place requests require a Keycloak bearer token.

| GET endpoint | Purpose |
| --- | --- |
| `/sources` | Datasets, licences, credit, import status and last successful import |
| `/metrics` | Stable metric IDs, definitions, units and aggregation rules |
| `/stations` | Find stations by provider, metric, location and radius |
| `/stations/{station_id}` | Provider identity, station coordinates, advertised or observed metrics and station metadata |
| `/observations` | Measurements and source metadata, ordered by end time |
| `/trends` | Daily extrema and sample counts for one station, metric and resolution |
| `/assessments` | Versioned station findings, recent change, seasonal comparisons and bounded record context |
| `/coverage` | First and last stored observations and attempted import intervals for one station |

Examples using a local API:

```sh
base=http://localhost:15000/api/v1
curl "$base/stations?latitude=52.52&longitude=13.405&radius_km=35&metric=temperature"
curl -G "$base/observations" --data-urlencode 'station=dwd:03379' \
  --data-urlencode 'metric=temperature' --data-urlencode 'resolution=hourly' --data-urlencode 'limit=2'
curl "$base/trends?station=dwd:03379&metric=precipitation&resolution=hourly"
curl "$base/coverage?station=dwd:03379&metric=precipitation"
```

An observations query with no stored records in the requested window returns:

```json
{"items":[],"next_cursor":null,"status":"no_data"}
```

- Supply `start` and `end` as RFC 3339 timestamps with a UTC offset. Bounds on observation end timestamps are inclusive. Observation requests default to seven days, can span at most 31 days across stations or 366 days for one station, and return up to 200 rows per page. For a stable series of pages, supply fixed time bounds and send `next_cursor` back as `cursor` with the same filters and order.
- Coordinates are WGS 84. Send latitude, longitude and radius together. The maximum radius is 300 km. Stations use `offset` pages. IDs are namespaced by provider and retain leading zeros. Historical stations can be returned by default. Set `active=true` to find currently listed stations.
- A zero is a measurement. Missing observations appear as gaps. A withdrawn record has a null value and carries a quality status of `withdrawn`. Corrections update the current observation and retain earlier revisions in PostgreSQL.
- Rainfall has two resolutions. `hourly` has disjoint increments and `rolling_24h` has overlapping complete windows. A UTC daily total is available only for exactly 24 complete hourly intervals. Daily temperature or gauge ranges summarize the values actually received. Gauge ranges are grouped by known gauge datum, or by unknown datum when none was reported.
- A coverage record gives the earliest and latest stored timestamps. Import windows identify partial or unavailable data and failures, so the interval between the earliest and latest timestamps can contain gaps. Window times describe what was requested and may overlap. Source attribution accompanies each observation.
- Errors use a JSON object with a stable `code`, an optional human-readable `error` and optional field-level `issues`. Geographic filtering, maximum query spans and page sizes, a PostgreSQL statement timeout, and a production ASGI concurrency limit bound resource use.

Regenerate the frontend API types after changing a public response:

```sh
python -m scripts.generate_openapi > /tmp/droplet-openapi.json
(cd frontend && bun run api:types /tmp/droplet-openapi.json)
```

Condition assessment rules and evidence requirements are documented in [Station condition assessments](condition-assessments.md).
