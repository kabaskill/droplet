# Configuration

Copy the root [.env.example](../.env.example) to `.env.local` for local development. The launcher loads it for the API, authentication service, Compose and transient ingestion timers. Keep real credentials out of Git and image builds.

## Database and cache

- `DATABASE_URL`: SQLAlchemy PostgreSQL URL using `postgresql+psycopg`. PostGIS and pg_trgm are required.
- `AUTH_DATABASE_URL`: PostgreSQL URL for Better Auth using `postgresql`, without the SQLAlchemy driver suffix.
- `DATABASE_POOL_SIZE` and `DATABASE_MAX_OVERFLOW`: default to 2 and 1 per API/job process.
- `REDIS_URL`: optional public-view cache and anonymous visit deduplication. Source ingestion does not depend on Redis. The separate cache warmer uses it; see [caching](caching.md).
- `GERMANY_PMTILES_PATH`: readable tile archive; the Jarvis API mounts it at `/app/maps/germany.pmtiles`.
- `POSTGRES_PASSWORD`: local Compose database bootstrap password; keep it consistent with the connection URLs. Changing it does not reset an existing database.

## Authentication

- `AUTH_MODE=better-auth`: normal authentication. `demo` is only for isolated development.
- `BETTER_AUTH_URL`: external application origin, such as `https://droplet.oguzkabasakal.com`.
- `BETTER_AUTH_SECRET`: random secret of at least 32 characters. Keep it stable across restarts.
- `AUTH_ISSUER`: external origin followed by `/auth`.
- `AUTH_JWKS_URL`: backend-reachable `/auth/jwks` endpoint, such as `http://droplet-auth:13000/auth/jwks`.
- `CORS_ORIGINS`: allowed browser origins; local default is `http://localhost:5173`.
- `SMTP_URL` and `AUTH_EMAIL_FROM`: enable the auth service's email transport when both are set.
- `AUTH_EMAIL_ENABLED`: API/UI flag for email recovery and email changes; set true only when the auth transport is configured. Public delivery is currently disabled.

The frontend calls same-origin `/api` and `/auth` paths. `/api/auth/config` supplies runtime auth mode and email capability. Local Vite proxies default to API port 15000 and auth port 13000; `VITE_API_PROXY_TARGET` and `VITE_AUTH_PROXY_TARGET` override them. No auth settings are baked into the frontend build.

## Schedules

`DROPLET_PEGELONLINE_SCHEDULE`, `DROPLET_UBA_SCHEDULE` and `DROPLET_DWD_SCHEDULE` use minute, hour and weekday fields in Europe/Berlin. Defaults are in `.env.example` and [ingestion](ingestion.md). Production timers are rendered from these settings; changing an environment file alone does not rewrite installed units.

```sh
.venv/bin/python scripts/ingestion_timers.py --env-file .env.local --output /tmp/droplet-timers
```

Stop/start the local launcher to reload transient timers. For Jarvis, copy regenerated timers to `~/.config/systemd/user/`, run `systemctl --user daemon-reload` and restart the three timers.

## Jarvis

Use the [backend](../deploy/jarvis/backend.env.example), [authentication](../deploy/jarvis/auth.env.example) and [PostgreSQL](../deploy/jarvis/postgres.env.example) templates. Private files live under `~/services/config/droplet/`. See [deployment](../deploy/jarvis/README.md) for service installation and the public proxy snippet. `CONTAINER_HOST` can select an existing local Podman service socket when needed for development.
