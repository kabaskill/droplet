# Isolated local development with Podman

Verified for checkpoint 2 on 28–29 October 2026. This setup runs PostgreSQL, Redis and Keycloak in Podman, with the API and Vite on the host. It is a development setup. No Jarvis configuration, data or credentials are used.

## Prerequisites and private configuration

Verified: Podman 5.8.9, Compose client 5.6.1 selected by `podman compose`, Python 3.12.15/3.12.16 and Node 26.13.0. The Compose client at `/usr/libexec/docker/cli-plugins/docker-compose` talks to Podman; no Docker daemon is required. `podman system connection list` must identify no unintended remote target. All published ports below bind to loopback.

Reuse the existing ignored `.env.local` for this stack. Do not replace credentials for existing volumes. For a new checkout, create it privately with the following entries, substituting randomly generated local passwords (URL-safe characters for the database password). Set mode `0600`, and never commit it.

```dotenv
POSTGRES_PASSWORD=<local-postgres-password>
KEYCLOAK_ADMIN_PASSWORD=<local-keycloak-password>
DATABASE_URL=postgresql+psycopg://droplet:<local-postgres-password>@127.0.0.1:15432/droplet
AUTH_MODE=keycloak
KEYCLOAK_URL=http://localhost:18080
KEYCLOAK_PUBLIC_URL=http://localhost:18080
KEYCLOAK_REALM=droplet
KEYCLOAK_CLIENT_ID=droplet-frontend
REDIS_URL=redis://127.0.0.1:16379/0
CELERY_BROKER_URL=redis://127.0.0.1:16379/0
CELERY_RESULT_BACKEND=redis://127.0.0.1:16379/0
CORS_ORIGINS=http://localhost:5173
```

The exact isolated Python environment setup is recorded in [checkpoint 1](checkpoint-1-record.md#commands-and-results). Install frontend dependencies from its lockfile with `npm ci` if absent. The checkpoint used the existing installed frontend dependencies. No dependency upgrade was needed.

## Startup and migration

From the repository root:

```sh
podman compose -p droplet-checkpoint-local -f compose.local.yml --env-file .env.local up -d
podman compose -p droplet-checkpoint-local -f compose.local.yml --env-file .env.local ps
podman compose -p droplet-checkpoint-local -f compose.local.yml --env-file .env.local exec -T postgres pg_isready -U droplet -d droplet
podman compose -p droplet-checkpoint-local -f compose.local.yml --env-file .env.local exec -T redis redis-cli ping
curl --fail http://localhost:18080/realms/droplet/.well-known/openid-configuration
```

Wait for Keycloak startup before signing in. The imported realm permits `http://localhost:5173`; use that hostname in the browser. Keycloak uses a persistent local development database, not a production database arrangement. Its bootstrap administrator is `local-admin`, with the private environment password. The import enables English and German on a fresh realm; existing realms are retained.

Start the API in one terminal (substitute your Python 3.12 environment path if different):

```sh
/tmp/droplet-checkpoint-1-py312/bin/python -c 'from dotenv import load_dotenv; load_dotenv(".env.local"); from backend.api.app import create_app; create_app().run(host="127.0.0.1", port=15000)'
```

`create_app()` initializes the database and runs the existing idempotent migrations. The verified migration versions are `001_measured_water_and_rainfall` and `002_saved_places`. Checkpoint 2 adds no schema migration. Start Vite in another terminal:

```sh
cd frontend
VITE_API_PROXY_TARGET=http://127.0.0.1:15000 node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5173 --strictPort
```

Open `http://localhost:5173`. The API is on loopback port 15000, PostgreSQL 15432, Redis 16379 and Keycloak 18080. This infrastructure-only Compose file starts no worker or scheduler. For a deliberate refresh of the existing measured sources, run from the root:

```sh
/tmp/droplet-checkpoint-1-py312/bin/python -c 'from dotenv import load_dotenv; load_dotenv(".env.local"); from backend.tasks.water import refresh_water_observations; print(refresh_water_observations())'
```

This contacts the existing PEGELONLINE/DWD sources and persists real observations. It is not a source expansion or synthetic data seed. One verified refresh produced 15 water and 16 rainfall records; Thüringen has no verified gauge in the current catalogue. Availability and counts can vary over time.

## Stop and recover

Stop Vite/API with Ctrl-C in their terminals, then:

```sh
podman compose -p droplet-checkpoint-local -f compose.local.yml --env-file .env.local stop
# Resume the same containers and volumes:
podman compose -p droplet-checkpoint-local -f compose.local.yml --env-file .env.local start
```

Then restart the host API and Vite with the commands above. This stop/start sequence was verified, preserving all 31 observations, migration versions and the saved/default Bavaria place. Dedicated project volumes are `postgres_data`, `redis_data` and `keycloak_data` under the Compose project name. Do not delete volumes or prune resources to recover a failed startup. Inspect `podman compose ... logs <service>` using the same project/file/env flags. Backup/restore and schema rollback rehearsal belong to checkpoint 3; stop/start is not a backup test.

## Checks

```sh
# Repository root
/tmp/droplet-checkpoint-1-py312/bin/python -m unittest discover -s backend/tests -q
# frontend/
node node_modules/eslint/bin/eslint.js .
node node_modules/typescript/bin/tsc -b --pretty false
node node_modules/vite/bin/vite.js build
node tests/i18n.test.ts
```

Results and browser coverage are in [checkpoint 2](checkpoint-2-record.md). Node emits a module-register deprecation warning and Vite reports a bundle over 500 kB; the build completes successfully. These warnings are not hidden by changed build thresholds.
