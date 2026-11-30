# Architecture history and compatibility

The architecture transition is complete. Droplet 0.2.0 was merged into `main` and deployed on Jarvis on 29 November 2026. FastAPI and the normalized observation store replaced the earlier Flask/measured-water application. [Architecture](architecture.md) and [system design](system-design.md) describe the running system.

## Deployment outcome

Jarvis runs the frontend, API, worker, scheduler, PostGIS, Redis and Keycloak with Podman. The existing Caddy and Cloudflare routes serve [Droplet](https://droplet.oguzkabasakal.com/).

The measurement database and Redis started with fresh volumes. Old application data, including saved places, was not imported. Keycloak accounts and subjects were preserved. No database backup was created for this reset, and the old measurement volume and source release were removed.

The BKG place index and PMTiles archive were copied to Jarvis. Initial backfills for PEGELONLINE, DWD and UBA completed by 30 November. A container-cleanup error that retriggered successful jobs was fixed; the initial backfill services are disabled. The regular worker and scheduler continue importing recent readings.

## Retained for compatibility

Older water/weather and typed evidence tables, parsers and repository helpers remain where schema initialization, upgrade or restore checks need them. This is compatibility code, not an unfinished production migration. New reads and source imports use `backend/platform`. Router registration is in `backend/api/app.py`; scheduled tasks are registered in `backend/workers/celery_app.py`.

Check these dependencies before removing legacy definitions. Alembic revision `0003_backfill_windows` rejects a destructive downgrade. Future schema changes use forward migrations and tested recovery procedures.

## Current limits

Stored history is uneven. Nearby readings are not city-wide measurements. Requested backfill periods do not guarantee complete provider coverage or enough history for seasonal comparisons. Redis cache loss is recoverable for reads; PostgreSQL stores the permanent measurements and saved places.

See [Jarvis operations](../deploy/jarvis/operations.md) for the deployed paths and service commands, and [deployment](../deploy/jarvis/README.md) for later updates.
