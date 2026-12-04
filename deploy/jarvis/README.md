# Jarvis deployment

The public site at [droplet.oguzkabasakal.com](https://droplet.oguzkabasakal.com/) runs the `optimized-v2` runtime as of 4 December 2026. This branch is deployed for validation and has not been merged into `main`. The existing weather database and geographic assets were retained.

## Services and paths

Persistent containers are the frontend, one-process FastAPI API, Better Auth, PostgreSQL/PostGIS and a bounded Redis read cache. Three systemd timers start temporary ingestion containers. There is no separate worker, scheduler or task broker. The public proxy sends Droplet requests to the frontend, which routes `/api/*` to FastAPI and `/auth/*` to Better Auth.

The deployed branch source is `~/projects/droplet-optimized-trial`. Private production configuration lives in `~/services/config/droplet/{backend,auth,postgres}.env`; maps remain under `~/services/data/droplet/maps`. Quadlets live in `~/.config/containers/systemd/`, timers and job templates in `~/.config/systemd/user/`.

The isolated trial containers remain available on loopback ports 18010 (app) and 18025 (Mailpit), reached through the laptop SSH tunnel. Their private environment is `trial.env` in the branch source directory. They read shared weather tables and use the restricted `droplet_optimized_test` schema for accounts/saves; production uses public auth tables. Keep those database search paths and issuers separate.

## Build and configure

From the reviewed branch checkout:

```sh
podman build -f deploy/jarvis/backend.Dockerfile -t localhost/droplet-backend:optimized-v2 .
podman build -f deploy/jarvis/auth.Dockerfile -t localhost/droplet-auth:optimized-v2 .
podman build -f deploy/jarvis/frontend.Dockerfile -t localhost/droplet-frontend:optimized-v2 .
```

Use the [backend](backend.env.example), [auth](auth.env.example) and [database](postgres.env.example) templates. Generate a private random auth secret and keep it stable. Public `BETTER_AUTH_URL` is `https://droplet.oguzkabasakal.com`; the API issuer is that origin plus `/auth`. Public account email remains disabled pending a delivery decision. [Configuration](../../docs/configuration.md) explains the settings.

## Install or update

Review schema compatibility and take appropriate database recovery copies before future schema changes. An image update must not reset volumes. Suspend timers and stop any active ingestion services before a database maintenance window:

```sh
systemctl --user stop droplet-sync-{pegelonline,uba,dwd}.timer
systemctl --user stop droplet-sync@{pegelonline,uba,dwd}.service
```

Apply both application and authentication migrations using the new images:

```sh
podman run --rm --network projects --env-file ~/services/config/droplet/backend.env localhost/droplet-backend:optimized-v2 python -m alembic upgrade head
podman run --rm --network projects --env-file ~/services/config/droplet/auth.env localhost/droplet-auth:optimized-v2 node src/migrate.ts
```

Install the service definitions and timers. The committed timers use defaults; render replacements with `scripts/ingestion_timers.py --env-file <private-settings> --output <directory>` when overriding schedules.

```sh
mkdir -p ~/.config/containers/systemd ~/.config/systemd/user
cp deploy/jarvis/quadlet/* ~/.config/containers/systemd/
cp deploy/jarvis/systemd/* ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user restart droplet-postgres.service droplet-redis.service
systemctl --user restart droplet-auth.service droplet-backend.service
systemctl --user restart droplet-frontend.service
systemctl --user enable --now droplet-sync-{pegelonline,uba,dwd}.timer
```

A PostgreSQL restart can stop dependent trial services too; restart their auth, API and frontend if that environment is installed. On an existing installation, prefer restarting only components whose image/configuration changed. Quadlets' `WantedBy=default.target` starts persistent services with the user manager; ensure user lingering is enabled for unattended operation.

Import [site.Caddyfile](site.Caddyfile) inside the existing public Caddy site, replacing only Droplet's handler. Preserve the external HTTPS scheme and hostname. Validate the complete configuration before restarting/reloading the outer proxy. Do not expose auth/database/cache container ports publicly.

Run the [operations checks](operations.md#verification), including a real source job, public session/API checks, saved places and a map range request. Initial historical backfill services remain disabled; timers perform incremental work.

## Recovery

Use a previously tested image only if it supports the current schema and auth configuration. The retired identity/worker images and their unused storage have been removed; they are not a supported fallback. If database recovery is needed, restore a verified current backup into a separate database and test it before replacing live data. Never assume a destructive downgrade restores lost data.
