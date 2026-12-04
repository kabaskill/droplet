# Architecture

The optimized runtime from `main` runs on Jarvis using Podman, behind Caddy and Cloudflare. It has a browser application, an API, background import jobs, a database and an identity service. Browsing measurements does not require an account.

```mermaid
flowchart LR
    User[Browser] --> UI[React application]
    UI --> API[FastAPI]
    UI --> Login[Better Auth]
    Login --> DB
    UI --> Assets[Map fonts and sprites]
    API --> DB[(PostgreSQL and PostGIS)]
    API --> Cache[(Redis snapshot cache)]
    API --> Tiles[Local PMTiles file]
    Timers[Systemd user timers] --> Job[Temporary CLI container]
    Job --> Providers[PEGELONLINE, DWD and UBA]
    Job --> DB
```

## Components

**Frontend:** React, TypeScript and Vite+. TanStack Router handles pages; TanStack Query fetches and refreshes data. Zustand holds UI preferences and authentication state. MapLibre draws the map and reads Protomaps PMTiles. Tailwind and the project's shadcn/Radix components provide styling and controls.

**API:** FastAPI validates requests and reads stored measurements. It searches places, selects nearby stations, returns history and computes assessments. It also serves the map archive and manages saved places. Environmental read requests do not fetch provider data.

**Database:** PostgreSQL is the source of truth. PostGIS handles coordinates, distances and boundaries; pg_trgm supports place-name search. Alembic applies schema changes before the app starts.

**Ingestion:** Systemd timers start short-lived CLI containers per source, then release their memory after exit. Manual synchronization and backfills use the same importer. See [ingestion](ingestion.md) for cadence, locks, checkpoint compaction and limits.

**Redis:** Supplies an optional, bounded city snapshot cache. Redis is not the permanent measurement store.

**Identity:** Better Auth handles email/password credentials and cookie sessions. It issues short-lived API JWTs; FastAPI also checks active sessions in PostgreSQL. Saved places are scoped to that authenticated subject.

## Code layout

- `frontend/src/components/app`: map, sidebar, trends, readings and assessments.
- `frontend/src/routes`: page routes and error handling.
- `frontend/src/features/auth`: sign-in, session and profile controls.
- `frontend/src/services`: API clients and generated observation types.
- `backend/api`: FastAPI routes and response models.
- `backend/platform`: current provider adapters, writes, queries, discovery projection and assessments.
- `backend/repositories`: place search, station ranking, saved places and cache generations, plus retained legacy helpers.
- `backend/migrations`: schema creation and upgrades.
- `backend/cli.py`, `backend/schedules.py` and `deploy/jarvis/systemd`: scheduled source imports.
- `auth/src`: Better Auth service, migrations and audited administrator bootstrap.
- `scripts/dev.py`: local service lifecycle.
- `deploy/jarvis`: production images, service definitions, backfill units and operations guides.

Read [system design](system-design.md) for runtime behavior and [architecture history and compatibility](architecture-assessment.md) for the legacy boundary.

See [public city caching](caching.md) for shared topic snapshots, adaptive warming of 20 municipalities, anonymous demand counts and version-checked invalidation.
