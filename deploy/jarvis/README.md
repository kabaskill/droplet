# Jarvis deployment

Droplet 0.2.0 is running at [droplet.oguzkabasakal.com](https://droplet.oguzkabasakal.com/). It was deployed on 29 November 2026 using Podman and the existing Caddy/Cloudflare routing. The initial source backfills completed by 30 November. See [operations](operations.md) for paths, service status and backfill management.

## Running services

The Quadlets in [quadlet](quadlet/) define the frontend, FastAPI backend, Celery worker and scheduler, PostgreSQL/PostGIS, Redis and Keycloak. The application images use the `0.2.0` tag. Services share the existing `projects.network`; Caddy routes `/api/*` to the backend, `/auth/*` to Keycloak and other paths to the frontend without stripping prefixes.

The database and Redis were reset for this release without creating a database backup. Keycloak accounts were retained; old measurements and saved places were not imported. The old measurement volume is no longer available for rollback. This was a one-time reset, not the normal update procedure.

## Configuration and assets

The deployed environment files are under `~/services/config/droplet/`. The [backend](backend.env.example), [PostgreSQL](postgres.env.example) and [Keycloak](keycloak.env.example) examples describe their settings. Keep the database password and connection URL consistent. Preserve the existing realm, subjects and issuer settings when updating Keycloak.

The frontend gets sign-in configuration from the API at runtime. Keycloak uses the Droplet login theme with email/password sign-in. External identity providers are disabled. See [configuration](../../docs/configuration.md) and [sign-in](../../docs/sign-in.md).

Maps and geographic import files are under `~/services/data/droplet/`. The backend mounts the PMTiles directory at `/app/maps`; the place index is already imported. [Map setup](../../docs/map-discovery.md) explains how to replace these assets when needed.

## Build images

Run from `~/projects/droplet` on Jarvis:

```sh
podman build -f deploy/jarvis/backend.Dockerfile -t localhost/droplet-backend:0.2.0 .
podman build -f deploy/jarvis/frontend.Dockerfile -t localhost/droplet-frontend:0.2.0 .
podman build -f infrastructure/keycloak.Dockerfile -t localhost/droplet-keycloak:0.2.0 .
```

These are the current release tags. Use new tags for a later release and update its Quadlets together. Keep the previous working images until the update is verified.

## Update the application

Normal updates preserve the database, Redis and Keycloak volumes. Review schema changes and take any required recovery copies before applying them.

1. Sync the reviewed release in `~/projects/droplet` and build its images with Podman. For the latest `main`, first confirm the checkout has no local changes, then run:

```sh
git -C ~/projects/droplet switch main
git -C ~/projects/droplet pull --ff-only origin main
```
2. Stop application writes before applying schema changes:

```sh
systemctl --user stop droplet-scheduler.service droplet-worker.service droplet-frontend.service droplet-backend.service
podman run --rm --network projects --env-file ~/services/config/droplet/backend.env localhost/droplet-backend:0.2.0 alembic upgrade head
```

3. Copy the release's Quadlets into `~/.config/containers/systemd/`, reload systemd and start the application:

```sh
systemctl --user daemon-reload
systemctl --user start droplet-backend.service droplet-frontend.service droplet-worker.service droplet-scheduler.service
```

Use the new release's image tag in the migration command. Restart Keycloak when its image or theme changes. Do not replace its realm or user storage as part of an application update.

4. Run the [operations checks](operations.md#verification). Verify API readiness inside the backend container, the public API and city readings, map range responses, Trends and the email sign-in flow. Keep initial backfill services disabled unless another historical import is intended.

## Recovery

For an image-only regression, stop the affected services, select the previous compatible image tags in their Quadlets, reload systemd and restart them. A previous image must support the current schema.

For database recovery, use a verified backup of the current database and restore into a separate volume first. The November 2026 reset did not leave a backup of the earlier measurement database. Do not assume a destructive Alembic downgrade can recover it. [Testing](../../docs/testing.md#schema-and-recovery-checks) describes restore verification.
