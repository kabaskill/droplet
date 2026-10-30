# Isolated local development with Podman

Verified through checkpoint 4 on 28–29 October 2026. This setup runs PostgreSQL, Redis and Keycloak in Podman, with the API and Vite on the host. It is a development setup. No Jarvis configuration, data or credentials are used.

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

The exact isolated Python environment setup is recorded in [checkpoint 1](checkpoint-1-record.md#commands-and-results). Install frontend dependencies with `cd frontend && bun install --frozen-lockfile`. Checkpoint 5 adds MapLibre, PMTiles and the Protomaps style package. See [map discovery](map-discovery.md) for the BKG index, tile preparation and the required pre-existing-database upgrade to the new PostGIS volume.

## Startup and migration

Checkpoint 5 uses a new `postgres_geo_data` volume and PostGIS image. Before running `up` against an existing checkpoint-4 installation, follow the [backup/restore upgrade](map-discovery.md#upgrade-and-recovery). The old `postgres_data` volume remains preserved; new containers do not automatically copy it.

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
/tmp/droplet-checkpoint-5/venv/bin/python -c 'from dotenv import load_dotenv; load_dotenv(".env.local"); from backend.api.app import create_app; create_app().run(host="127.0.0.1", port=15000)'
```

`create_app()` initializes the database and runs the existing idempotent migrations. The verified migration versions are `001_measured_water_and_rainfall`, `002_saved_places`, `003_environment_evidence` and `004_measured_weather`. Back up before any schema upgrade; see recovery below. Start Vite in another terminal:

```sh
cd frontend
VITE_API_PROXY_TARGET=http://127.0.0.1:15000 node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5173 --strictPort
```

Open `http://localhost:5173`. The API is on loopback port 15000, PostgreSQL 15432, Redis 16379 and Keycloak 18080. This infrastructure-only Compose file starts no worker or scheduler. For a deliberate refresh of the existing measured sources, run from the root:

```sh
/tmp/droplet-checkpoint-5/venv/bin/python -c 'from dotenv import load_dotenv; load_dotenv(".env.local"); from backend.tasks.water import refresh_water_observations; print(refresh_water_observations())'
```

This contacts the existing PEGELONLINE/DWD sources and persists real observations. It includes expanded gauge/Q and hourly temperature imports, with no synthetic data seed. The checkpoint-4 refresh produced 15 primary water records, 58 gauge/place records, 15 discharge records, 16 rainfall records and 732 hourly temperature records; Thüringen has no verified gauge in the current catalogue. Availability and counts can vary over time.

## Stop and recover

Stop Vite/API with Ctrl-C in their terminals, then:

```sh
podman compose -p droplet-checkpoint-local -f compose.local.yml --env-file .env.local stop
# Resume the same containers and volumes:
podman compose -p droplet-checkpoint-local -f compose.local.yml --env-file .env.local start
```

Then restart the host API and Vite with the commands above. This stop/start sequence was verified, preserving all 31 observations, migration versions and the saved/default Bavaria place. Active project volumes are `postgres_geo_data`, `redis_data` and `keycloak_data`; `postgres_data` is the retained pre-checkpoint-5 database volume under the Compose project name. Do not delete volumes or prune resources to recover a failed startup. Inspect `podman compose ... logs <service>` using the same project/file/env flags. Checkpoint 3 separately verified PostgreSQL backup/restore and schema rollback; stop/start itself is not a backup test.

## Checks

```sh
# Repository root
/tmp/droplet-checkpoint-5/venv/bin/python -m unittest discover -s backend/tests -q
# frontend/
node node_modules/eslint/bin/eslint.js .
node node_modules/typescript/bin/tsc -b --pretty false
node node_modules/vite/bin/vite.js build
node tests/i18n.test.ts
```

Results and browser coverage are in [checkpoint 2](checkpoint-2-record.md), [checkpoint 3](checkpoint-3-record.md) and [checkpoint 4](checkpoint-4-record.md). Node emits a module-register deprecation warning and Vite reports a bundle over 500 kB; the build completes successfully. These warnings are not hidden by changed build thresholds.

## Independent ingestion jobs

For a continuously refreshing local stack, run a worker in one terminal and beat in another. Checkpoint 4 verified the three tasks through a temporary `checkpoint4` queue, then stopped that worker; beat is not left running automatically.

```sh
# Repository root; each command runs in its own terminal.
/tmp/droplet-checkpoint-5/venv/bin/python -c 'from dotenv import load_dotenv; load_dotenv(".env.local"); from backend.workers.celery_app import celery_app; celery_app.worker_main(["worker", "--loglevel=INFO", "--concurrency=3"])'
/tmp/droplet-checkpoint-5/venv/bin/python -c 'from dotenv import load_dotenv; load_dotenv(".env.local"); from backend.workers.celery_app import celery_app; celery_app.start(["beat", "--loglevel=INFO", "--schedule=/tmp/droplet-local-beat"])'
```

Beat schedules `droplet.refresh_gauge_observations`, `droplet.refresh_rainfall_observations` and `droplet.refresh_temperature_observations` independently. Do not run multiple beat processes. Stop worker/beat with Ctrl-C before schema recovery. Publication, freshness, retention and task limits are in the [current water/weather policies](measured-water-weather.md). The synchronous manual refresh above still works, now returning separate per-product results.

## Checkpoint-3 backup, restore and rollback

These commands target only the isolated local PostgreSQL container. No volume reset is needed. Preserve `.env.local` and the Keycloak volume separately: PostgreSQL backups include app account links and saved places, but not Keycloak's development identity database. The checkpoint verified existing Keycloak sign-in against its retained volume; it did not rehearse identity-provider disaster recovery.

Stop worker/beat and API before upgrading or rolling back. A normal `pg_dump` is transactionally consistent; avoid concurrent writers when comparing it row-for-row with a running database. Use a private ignored directory rather than `/tmp` for backups that must survive reboot:

```sh
mkdir -p .local-backups/checkpoint-3
chmod 700 .local-backups .local-backups/checkpoint-3
# Choose a new filename for each backup; do not overwrite the only recovery copy.
podman exec droplet-checkpoint-local-postgres-1 pg_dump -U droplet -d droplet -Fc > .local-backups/checkpoint-3/manual.dump
chmod 600 .local-backups/checkpoint-3/manual.dump

# Apply migrations explicitly (API startup also performs this).
/tmp/droplet-checkpoint-5/venv/bin/python -c 'from dotenv import load_dotenv; load_dotenv(".env.local"); from backend.models.database import engine; from backend.models.water_migrations import migrate_water_schema; migrate_water_schema(engine)'

# Restore into a NEW clone. If this name already exists, choose another name.
podman exec droplet-checkpoint-local-postgres-1 createdb -U droplet droplet_manual_restore
podman exec -i droplet-checkpoint-local-postgres-1 pg_restore -U droplet -d droplet_manual_restore --no-owner --exit-on-error < .local-backups/checkpoint-3/manual.dump
```

Rotate the restored database's cache namespace before reading it through the API. This prevents surviving Redis keys from matching an older restored generation:

```sh
/tmp/droplet-checkpoint-5/venv/bin/python - <<'PY'
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from backend.models.water_migrations import migrate_water_schema
from backend.repositories.environment import rotate_cache_namespace
load_dotenv('.env.local')
engine = create_engine(make_url(os.environ['DATABASE_URL']).set(database='droplet_manual_restore'))
migrate_water_schema(engine)
with Session(engine) as session:
    rotate_cache_namespace(session)
    session.commit()
engine.dispose()
PY
```

Inspect the clone and compare measured counts, revision counts and saved/default-place links before changing any local connection configuration. Do not point the app at the clone containing rehearsal fixtures. No restore-over-primary or drop-database command is necessary for verification.

To use checkpoint-2 code after an upgrade, stop new readers/writers, back up, then remove the additive foundation schema and its `003`/`004` markers. For checkpoint-3 code, use the evidence-preserving checkpoint-4 rollback below instead. Old code rejects a newer marker. The rollback intentionally discards the foundation audit trail **in the selected database**; retain the backup to recover it. Baseline observations, saved places and legacy tables survive. The explicit CLI is:

```sh
# Supply DATABASE_URL explicitly for the intended isolated database.
/tmp/droplet-checkpoint-5/venv/bin/python -m backend.models.environment_rollback --confirm-remove-foundation
```

The CLI does not load `.env.local` or pick a default database. For a clone rehearsal without printing credentials, use this equivalent explicit selection:

```sh
/tmp/droplet-checkpoint-5/venv/bin/python - <<'PY'
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from backend.models.environment_rollback import rollback_foundation
load_dotenv('.env.local')
engine = create_engine(make_url(os.environ['DATABASE_URL']).set(database='droplet_manual_restore'))
rollback_foundation(engine)
engine.dispose()
PY
```

Check out the intended older code only after rollback, then restart its API/worker. A later forward migration rebuilds honest legacy provenance from compatibility rows, not the removed original revision trail; restore the saved foundation backup when that trail is needed.

The repeatable PostgreSQL integration rehearsal requires a fresh baseline-shaped clone whose name ends in `_restore`. It checks migration twice, saved/default links, namespace rotation, rollback/re-upgrade, independent refresh locks and concurrent corrections. It leaves synthetic test readings **only in that clone**:

```sh
# Explicit clone selection, never the app database.
/tmp/droplet-checkpoint-5/venv/bin/python - <<'PY'
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from backend.tests.verify_environment_postgres import verify
load_dotenv('.env.local')
engine = create_engine(make_url(os.environ['DATABASE_URL']).set(database='droplet_manual_restore'))
verify(engine)
engine.dispose()
PY
```

Alternatively supply `CHECKPOINT_RESTORE_DATABASE_URL` privately and run `python -m backend.tests.verify_environment_postgres`. A clone that already has migration 003 is rejected until deliberately rolled back or replaced by a newly restored baseline backup. Existing unrelated databases/volumes are never pruned.

## Checkpoint-4 recovery without deleting evidence

Use the same private backup/restore workflow above, with a new directory and new clone names. The checkpoint used `.local-backups/checkpoint-4/before.dump` (pre-upgrade) and `final.dump` (post-import), plus databases `droplet_checkpoint4_upgrade_restore` and `droplet_checkpoint4_snapshot_restore`. Do not overwrite those recovery copies or restore over the primary during a rehearsal.

Migration 004 adds discharge and gauge-coverage tables, and seeds topic cache counters. Temperature uses checkpoint 3's existing typed table. Rolling back to checkpoint-3 code removes only marker 004 and rotates the cache namespace; all evidence, tables, saved places and user data remain. Stop API/worker/beat, back up, explicitly select the intended database, then run:

```sh
# DATABASE_URL must explicitly identify the intended database; no implicit .env load.
/tmp/droplet-checkpoint-5/venv/bin/python -m backend.models.weather_rollback --confirm-rollback-weather
```

For an isolated clone rehearsal, this avoids exposing credentials:

```sh
/tmp/droplet-checkpoint-5/venv/bin/python - <<'PY'
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from backend.models.weather_rollback import rollback_weather
load_dotenv('.env.local')
engine = create_engine(make_url(os.environ['DATABASE_URL']).set(database='droplet_checkpoint4_snapshot_restore'))
rollback_weather(engine)
engine.dispose()
PY
```

Run checkpoint-3 code only after removing the newer marker. Forward migration safely re-adds it and retains all recorded Q/temperature/history. If older workers ran during rollback, re-upgrading invalidates their old response contracts. Restart the current source jobs to refresh evidence; they cannot recover temperature hours outside the import overlap that were never recorded. The full foundation rollback is for returning to checkpoint 2 and does delete typed evidence in the selected database; it is not the checkpoint-4 rollback.
