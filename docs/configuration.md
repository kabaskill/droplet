# Configuration

Use root [.env.example](../.env.example) as the template for local `.env.local`. The development launcher loads it for the API, worker, scheduler and Compose. Direct Python and Alembic commands require exported settings; see [local development](local-development.md).

The frontend calls the same-origin `/api` path. Sign-in settings come from `/api/auth/config` at runtime. No frontend environment file or build-time Keycloak settings are needed. `VITE_API_PROXY_TARGET` optionally changes the development proxy target; its default is `http://127.0.0.1:15000`.

## Required settings

- `DATABASE_URL`: SQLAlchemy PostgreSQL connection URL using the `psycopg` driver. The application needs PostgreSQL with PostGIS and pg_trgm.
- `REDIS_URL`: cache and default Celery broker/result connection.
- `AUTH_MODE`: `keycloak` for normal use. `demo` is for isolated development and accepts a fixed demo identity; never enable it on a public deployment.
- `KEYCLOAK_URL`: Keycloak address reachable by the backend.
- `KEYCLOAK_PUBLIC_URL`: Keycloak address reachable by the browser and expected token issuer. Include `/auth` when deployed with that relative path.
- `KEYCLOAK_REALM` and `KEYCLOAK_CLIENT_ID`: existing realm and frontend client.
- `GERMANY_PMTILES_PATH`: readable Germany tile archive. The local default is `.local-data/checkpoint-5/germany.pmtiles`; the Jarvis Quadlet sets the mounted path.

`POSTGRES_PASSWORD` and `KEYCLOAK_ADMIN_PASSWORD` in the local template configure Compose containers. They are separate from the application's connection and sign-in settings. Changing bootstrap passwords does not reset existing accounts or volumes.

## Optional settings

- `KEYCLOAK_SOCIAL_PROVIDERS`: comma-separated enabled aliases (`google`, `github`), after configuring those providers in Keycloak.
- `CORS_ORIGINS`: comma-separated browser origins; defaults to `http://localhost:5173`.
- `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND`: override `REDIS_URL` only when separate Redis connections are needed.
- `DROPLET_PEGELONLINE_SCHEDULE`, `DROPLET_DWD_SCHEDULE`, `DROPLET_UBA_SCHEDULE`: minute, hour and day-of-week fields in Europe/Berlin. Defaults are in the root template.
- `CONTAINER_HOST`: optional Podman service socket for local infrastructure commands.

Restart application processes after changing settings. An existing frontend build picks up auth settings on page reload because configuration comes from the API.

## Jarvis

Use the [backend](../deploy/jarvis/backend.env.example), [PostgreSQL](../deploy/jarvis/postgres.env.example) and [Keycloak](../deploy/jarvis/keycloak.env.example) templates. Copy them to the paths referenced by the Quadlets under `~/services/config/droplet/`, replace placeholders and restrict access. Preserve existing Keycloak identity and storage settings during migration. Follow the [migration runbook](../deploy/jarvis/README.md) before changing services.

Environment files are ignored by Git and container builds. Commit only examples without credentials. Old local environment files removed during the 0.2 cleanup were archived under ignored `.local-backups/pre-merge-env-20261129/`; they are not used by the app.
