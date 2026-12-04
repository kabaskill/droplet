# Architecture history and compatibility

Droplet 0.2.0 introduced FastAPI and the normalized observation store on 29 November 2026. The `optimized-v2` branch replaces persistent ingestion processes with systemd jobs and replaces the separate heavyweight identity runtime with Better Auth. The optimized runtime is merged into `main` and deployed on Jarvis. The `legacy` branch preserves pre-merge `main` at `c8fa75fe`, including the previous worker and identity implementation.

## Runtime

The public frontend, FastAPI API and Better Auth service share the existing Caddy/Cloudflare route. PostgreSQL/PostGIS stores measurements, geography, accounts and saved places. Redis is an expendable read cache. Timers launch short-lived ingestion containers and no ingestion process remains between runs. See [architecture](architecture.md), [ingestion](ingestion.md) and [operations](../deploy/jarvis/operations.md).

The temporary trial containers and SSH tunnel were retired after the merge. Public authentication uses the public auth tables. The inactive isolated test schema is retained as data, but no production service depends on it. Legacy source is an archive, not a drop-in database/auth rollback.

## Compatibility boundary

Older water/weather and typed evidence tables, parsers and repository helpers remain where schema initialization, upgrade or restore checks depend on them. These are database compatibility helpers, not an alternative worker runtime. Current reads and source imports use `backend/platform`; router registration is in `backend/api/app.py`, and schedules are in `backend/schedules.py`.

Alembic revision `0003_backfill_windows` rejects a destructive downgrade. Future schema changes use forward migrations and verified recovery procedures. Historical entries in the changelog describe past releases, not supported deployment choices.

## Limits

Nearby readings are not city-wide measurements. Source history is uneven and requested backfills do not guarantee complete coverage. Mailpit remains a test email capture tool; public outbound email and monitoring are deferred. A faster weather feed is also separate from changing the job scheduler.
