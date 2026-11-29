# Migration status

The current local branch uses FastAPI and a normalized observation store. Earlier documents described a Flask/measured-water baseline and a sequence of checkpoints. Those descriptions are not the current runtime architecture; [architecture](architecture.md) and [system design](system-design.md) are the reference.

```mermaid
flowchart LR
    Legacy[Earlier measured-data and typed evidence tables] --> Migration[Alembic baseline and normalized import]
    Migration --> Store[Normalized observations and revisions]
    Store --> Reads[Public API, discovery and assessments]
    Providers[Scheduled source adapters] --> Store
    Accounts[Existing Keycloak subjects and saved places] --> Preserved[Retained account identity and choices]
```

## Implemented

- FastAPI routes with bounded public station/history queries and generated frontend contracts.
- PEGELONLINE, DWD and UBA adapters with scheduled synchronization and resumable backfills.
- PostGIS place discovery, local BKG search and a PMTiles basemap.
- City-first Explore, a separate Trends route, saved/default places and Keycloak profile access.
- Versioned station assessments with independent daily/weekly change and guarded historical comparisons.

## Retained for compatibility

Older water/weather and typed evidence tables, parsers and repository helpers still exist. Migration code imports compatible records into the normalized schema. Their presence does not mean old endpoints or jobs remain active. Current router registration is in `backend/api/app.py`; scheduled tasks are registered in `backend/workers/celery_app.py`.

Do not delete legacy data as incidental cleanup. First establish which migration, restore or compatibility paths still depend on it. Alembic revision `0003_backfill_windows` deliberately rejects a downgrade; application rollback and backups are the recovery path.

## Remaining limits

Stored history is uneven. Nearby readings are not city-wide measurements. Five-year CLI backfills do not necessarily satisfy the seasonal baseline requirements. Assessments read history directly, and imports can be large. Redis cache loss is recoverable for reads, but PostgreSQL data loss is not.

Local verification does not establish production deployment. Production images, volumes, issuer settings, map assets, backup recovery and gateway routing must be checked during an explicitly scheduled release. The [existing runbook](../deploy/jarvis/README.md) covers that procedure.
