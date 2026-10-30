> **17 October 2026:** Production now uses raw measured water/rainfall data.
> The older index/AI/climate architecture below is retained as historical context.
> See [the measured-water release](docs/water-implementation.md) and
> [deployment instructions](deploy/jarvis/README.md) for the current app.

# Droplet Docs

The [current implementation plan](docs/implementation-plan.md) governs the authorized local overhaul, review/commit checkpoints, and Podman workflow; Jarvis is outside its implementation scope. Checkpoint 1 produced an [English/German experience proposal](docs/environmental-experience.md), [evidence contract](docs/environmental-evidence-contract.md), and [source register](docs/environmental-source-register.md), with [decisions and local verification](docs/checkpoint-1-record.md). Checkpoint 2 implemented [English/German localization](docs/localization.md) for the existing measured-water app, with [verification evidence](docs/checkpoint-2-record.md) and [local Podman startup instructions](docs/local-development.md). Checkpoint 3 added the [environmental data and cache foundation](docs/environment-foundation.md), with [migration/recovery verification](docs/checkpoint-3-record.md). Checkpoint 4 expanded [measured water and weather](docs/measured-water-weather.md), with [end-to-end verification](docs/checkpoint-4-record.md). Checkpoint 5 added [local map and place discovery](docs/map-discovery.md), with [verification and recovery evidence](docs/checkpoint-5-record.md). Implementation is stopped before checkpoint 6a; these local changes are not deployed. The [source research](docs/environmental-data-research-2026-10-28.md) records broader options and limitations.

Droplet is Germany's Platform: an operational dashboard for monitoring regional water conditions, source freshness, forecast pressure, and AI-assisted observations.

## Documents

- [How to Use Droplet](./docs/usage.md): user-facing guide for navigation, refreshes, accounts, and AI analysis.
- [Data Flow](./docs/dataflow.md): how environmental data moves from sources into snapshots, read models, caches, and the frontend.
- [Source Normalization](./docs/source-normalization.md): backend-only climate source normalization for water/weather, sunlight, air quality, and exploratory CO2 context.
- [Snapshot Model And Calculations](./docs/snapshot-model-and-calculations.md): transparent explanation of source handling, snapshot structures, scoring formulas, and known limitations.
- [Architecture](./docs/architecture.md): service layout, runtime components, backend layers, frontend layers, and deployment notes.
- [Production Readiness](./docs/production-readiness.md): what is already production-shaped and what must be hardened before real SaaS operation.
- [Interview Notes](./docs/interview-notes.md): concise talking points for presenting Droplet in a senior full stack interview.
- [Auth Modes](./docs/auth.md): demo auth and local Keycloak setup.
- [Prototype Architecture](./docs/prototype-architecture.md): original resilience notes.

## System At A Glance

```mermaid
flowchart LR
  Sources[Environmental sources] --> Worker[Celery ingestion worker]
  Worker --> DB[(PostgreSQL)]
  DB --> API[Flask API]
  API <--> Cache[(Redis)]
  API --> Frontend[React workspace]
  Keycloak[Optional account sign-in] --> API
  Frontend -. AI sign-in .-> Keycloak
```

Droplet stores normalized reservoir snapshots in PostgreSQL. The backend builds stable read models from those snapshots, caches frequently used responses in Redis, and serves the public dashboard through the React app. Optional accounts unlock AI analysis and saved history.

### Local city and station discovery (checkpoint 5)

MapLibre now displays a locally served Germany PMTiles basemap with city/village search backed by BKG GN250, municipality boundaries and PostGIS queries. Choose gauge level, discharge, rainfall or temperature and inspect individual station evidence. Nearby readings never imply uniform city conditions. See [map sources, preparation and recovery](docs/map-discovery.md) and [checkpoint verification](docs/checkpoint-5-record.md). Existing installations must back up and restore into the new PostGIS volume before starting the updated API.
