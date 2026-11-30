# Architecture

Droplet 0.2.0 runs on Jarvis using Podman, behind Caddy and Cloudflare. It has a browser application, an API, background import jobs, a database and an identity service. Browsing measurements does not require an account.

```mermaid
flowchart LR
    User[Browser] --> UI[React application]
    UI --> API[FastAPI]
    UI --> Login[Keycloak]
    UI --> Assets[Map fonts and sprites]
    API --> DB[(PostgreSQL and PostGIS)]
    API --> Cache[(Redis snapshot cache)]
    API --> Tiles[Local PMTiles file]
    Beat[Celery Beat] --> Broker[(Redis task broker)]
    Broker --> Worker[Celery worker]
    Worker --> Providers[PEGELONLINE, DWD and UBA]
    Worker --> DB
```

## Components

**Frontend:** React, TypeScript and Vite+. TanStack Router handles pages; TanStack Query fetches and refreshes data. Zustand holds UI preferences and authentication state. MapLibre draws the map and reads Protomaps PMTiles. Tailwind and the project's shadcn/Radix components provide styling and controls.

**API:** FastAPI validates requests and reads stored measurements. It searches places, selects nearby stations, returns history and computes assessments. It also serves the map archive and manages saved places. Environmental read requests do not fetch provider data.

**Database:** PostgreSQL is the source of truth. PostGIS handles coordinates, distances and boundaries; pg_trgm supports place-name search. Alembic applies schema changes before the app starts.

**Workers:** Celery Beat schedules each source independently. A Celery worker downloads, checks and stores observations. The CLI runs the same importer for manual synchronization and historical backfills.

**Redis:** Supplies the Celery broker/result backend and an optional city snapshot cache. Redis is not the permanent measurement store.

**Identity:** Keycloak handles accounts and email/password credentials. Droplet stores saved places under the authenticated Keycloak subject.

## Code layout

- `frontend/src/components/app`: map, sidebar, trends, readings and assessments.
- `frontend/src/routes`: page routes and error handling.
- `frontend/src/features/auth`: sign-in, session and profile controls.
- `frontend/src/services`: API clients and generated observation types.
- `backend/api`: FastAPI routes and response models.
- `backend/platform`: current provider adapters, writes, queries, discovery projection and assessments.
- `backend/repositories`: place search, station ranking, saved places and cache generations, plus retained legacy helpers.
- `backend/migrations`: schema creation and upgrades.
- `backend/tasks` and `backend/workers`: scheduled source imports.
- `scripts/dev.py`: local service lifecycle.
- `deploy/jarvis`: production images, service definitions, backfill units and operations guides.

Read [system design](system-design.md) for runtime behavior and [architecture history and compatibility](architecture-assessment.md) for the legacy boundary.
