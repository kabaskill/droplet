# Local development and operations

Use Python 3.12, Podman with a Compose provider, and Vite+ with Node and Bun. Place local secrets in the ignored `.env.local` file. Settings are listed in `.env.example`.

```sh
test -x .venv/bin/python || uv venv --python 3.12
uv pip install --python .venv/bin/python -r backend/requirements.txt
(cd frontend && bun install --frozen-lockfile)
.venv/bin/python scripts/dev.py start
```

The launcher starts PostGIS, Redis and Keycloak with local Podman, applies Alembic, then starts Uvicorn, Vite+, a Celery worker and beat. The frontend is at `http://localhost:5173` and the API is at `http://localhost:15000`. The existing geographic files and import workflow are documented under [Map discovery](map-discovery.md). Send PMTiles to the path set by `GERMANY_PMTILES_PATH`. Set `AUTH_MODE=keycloak` for private per-account saves. Demo mode deliberately uses one shared local demo identity.

## Synchronization

Export the settings from `.env.local` into the shell before operating the database or CLI:

```sh
set -a
. ./.env.local
set +a
.venv/bin/alembic upgrade head
.venv/bin/python -m backend.cli backfill --source pegelonline --years 1
.venv/bin/python -m backend.cli backfill --source dwd --years 1
.venv/bin/python -m backend.cli backfill --source uba --years 1
.venv/bin/python -m backend.cli sync --source all
.venv/bin/python -m backend.cli status
```

A rerun of an interrupted, partial or failed backfill resumes its previous interval. Use a timezone-qualified `--end` to pin a specific request. Successful windows are committed with their observations. Failed station windows retain their attempts and can be retried. Provider requests use bounded streaming, timeouts and transient retries. Logs include source and window identifiers, run outcomes and request timings. `/healthz` reports process availability and `/readyz` checks PostgreSQL, PostGIS and the migrated schema.

| Source | Acquisition and coverage |
| --- | --- |
| PEGELONLINE | REST offers up to 31 days. Droplet records unavailable history, retains older measurements that were already stored and uses the gauge’s documented datum effective date. |
| DWD | Recent hourly station archives cover a rolling period of roughly 500 days. Checked historical archives take precedence where they overlap. Rainfall totals require a complete window. |
| UBA Luftdaten | Requests use day-sized windows and the source’s fixed CET timestamps. The hourly LQI endpoint supplies provisional pollutant records and local station context. Individual pollutants can be missing. |

PEGELONLINE runs hourly at :15, UBA hourly at :35, and DWD at 03:45 and 15:45 Europe/Berlin. DWD downloads larger station archives. Each `DROPLET_<SOURCE>_SCHEDULE` overrides its default using minute, hour and day-of-week cron fields. Restart Celery Beat after changing a schedule. Incremental checks accept published measurements through the latest completed UTC hour. Incremental windows overlap to recheck revisions and extend backwards from the last checkpoint after a disruption, subject to provider availability. Existing observations stay accessible during a provider or Redis outage.

Source response excerpts are normalized and checked before publication. Source URLs, content hashes and DWD archive hashes support diagnostics. Full raw archives are acquired into bounded temporary files and removed after parsing. Keep private database backups and independently verify restores. Store backups outside the checkout and keep the Keycloak data backup alongside the matching database backup.

## Checks

```sh
.venv/bin/python -m unittest discover -s backend/tests
(cd frontend && vp check && bun run typecheck && bun run test:i18n && vp build)
```

Set `DROPLET_TEST_DATABASE_URL` to an isolated PostGIS database with Alembic at head to include transactional integration tests. For a migration rehearsal restore a representative PostgreSQL dump into a separate local database and apply Alembic there. Compare saved places and source evidence counts against the baseline. The runbook describes rollback and preservation of new writes.

The November 20, 2026 rehearsal restored the measured-data backup with 2,578 observations, 45,858 localities and an existing saved place. It exercised a resumed backfill, isolated Keycloak accounts and the station details on desktop and mobile. A one-year rainfall trend for DWD station 03379 had a median response time of 48 ms across 20 sequential local requests after sample ingestion. This measurement covers the rehearsal database and one station.

See [Droplet sign-in](sign-in.md) to rebuild the login theme or enable Google and GitHub locally.
