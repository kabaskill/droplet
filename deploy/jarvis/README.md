# Jarvis migration runbook

For the deployed 0.2.0 layout, initial backfills and checks, see [Jarvis operations](operations.md).

See [operations](operations.md) for the deployed 0.2.0 services and initial backfills.

This is an operator procedure for a separately authorized deployment. Rehearse with a copy of the data in local Podman and record the image tags, backup checksums and row counts before scheduling cutover.

## Environment files

Start from [backend.env.example](backend.env.example), [postgres.env.example](postgres.env.example) and [keycloak.env.example](keycloak.env.example). Replace placeholder passwords, keep the database URL consistent and place the files at the paths used by the Quadlets under `~/services/config/droplet/`. Keep existing account storage and issuer settings during migration. The frontend reads public sign-in configuration from the API; it has no environment-specific build settings. See [configuration](../../docs/configuration.md).

## Prepare the data and images

1. Build and run the backend and frontend images locally using the Dockerfiles in this directory. Keep the current production backend, frontend and PostgreSQL image tags available for rollback. Capture the current Quadlets, gateway Caddy routing, application environment files and Keycloak realm configuration.
2. Prepare a PostgreSQL 16 image with PostGIS and pg_trgm. The proposed Quadlet uses `postgis/postgis:16-3.5-alpine`. Check availability of the exact image and verify the PostGIS extension can be created. Use a separate named volume for cutover so the existing PostgreSQL volume can remain frozen.
3. Prepare the German place index and PMTiles using [Map discovery](../../docs/map-discovery.md). Upload the tile archive to the directory mounted by the backend Quadlet. Preserve the current Keycloak volume and realm. Verify the issuer, client ID and public issuer URL against the existing browser configuration.
4. Make local rehearsal copies of the measured database and Keycloak data. Run a rehearsal from the existing PostgreSQL 16 engine into PostGIS 16. Verify existing accounts have the same Keycloak subjects and their saved/default places are visible. Legacy region entries remain stored and can be removed through the saved-place API. Record public query performance and compare representative source histories before and after normalization.

## Cut over

1. Pause application writes, then stop the old worker and scheduler. Take a final PostgreSQL custom-format dump with `pg_dump -Fc` and save role/privilege information separately. Back up the Keycloak database or volume using its current storage procedure with writers stopped. Store the dumps outside the service volumes, record checksums, and verify that `pg_restore --list` can read the database dump.
2. Start the PostGIS 16 service against the new volume and restore the dump with `pg_restore --exit-on-error`. Restore the expected roles, privileges and database ownership. Compare the source counts for the measured water/rainfall tables, saved places and, where present, typed evidence and geographic catalogues.
3. Before starting application containers, run `alembic upgrade head` in the new backend image with the destination database connection. Run extension DDL with a role that can install PostGIS and pg_trgm. If the application uses a distinct runtime role, grant it the required DML and sequence privileges on the new tables and keep schema-change privileges with the migration role. Import the local German place index after Alembic for deployments that predate PostGIS discovery. Compare evidence and saved-place counts again, inspect normalized history by station and validate coordinates.
4. Start the new FastAPI and frontend services. Ensure the edge Caddy routes `/api/*` to the backend without stripping `/api`, and `/auth/*` to Keycloak with the existing issuer configuration. Check `/healthz`, `/readyz`, `/api/openapi.json`, station and historical endpoints, and a `206` response to a PMTiles range request. Exercise a real sign-in and verify each account sees only its saves.
5. Start the worker and scheduler. Run the source backfills explicitly and stagger nationwide imports. Check `python -m backend.cli status` and `/api/v1/coverage`. Confirm a later incremental run advances coverage and the UI distinguishes missing, provisional and stale readings. The old measured release and database volume remain available throughout the verification window.

## Roll back

1. Stop the new scheduler, worker and writers. Take a fresh backup of the PostGIS database and back up any new account data before switching. Record the saved-place differences and any new measurement coverage.
2. Restore the old image tags, service definitions and gateway routing. Use the frozen original volume for a direct rollback, or restore the pre-cutover backup into a clean PostgreSQL 16 volume if needed. Verify old API behavior and account access before reopening writes.
3. Keep the new database backup for recovery of saved-place changes and normalized observations written after cutover. Reconcile those separately before a later migration. Legacy tables are retained by design. A destructive Alembic downgrade is unnecessary.

## Keycloak email sign-in theme

Build or load the image tagged `localhost/droplet-keycloak:0.2.0` before starting the Keycloak Quadlet. Select the Droplet login theme on the existing realm and keep external identity providers disabled. See [Droplet sign-in](../../docs/sign-in.md).

## Build the pinned images

Run from the project root on Jarvis:

```sh
podman build -f deploy/jarvis/backend.Dockerfile -t localhost/droplet-backend:0.2.0 .
podman build -f deploy/jarvis/frontend.Dockerfile -t localhost/droplet-frontend:0.2.0 .
podman build -f infrastructure/keycloak.Dockerfile -t localhost/droplet-keycloak:0.2.0 .
```

Quadlets use these exact tags. Update tags together for a later release.
