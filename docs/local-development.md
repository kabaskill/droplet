# Local development

Run commands from the repository root unless a command changes directory. The launcher is Linux-specific: it uses `/proc` to identify its processes.

## Requirements and setup

Use Python 3.12, Node with native TypeScript execution for the frontend tests, Bun, Vite+ (`vp` on PATH), Podman and a compatible Compose provider. The container image build supplies the Keycloak theme toolchain.

1. Create `.env.local` from [.env.example](../.env.example) if it does not exist. Set local database and Keycloak admin passwords; make the database URL match. Do not commit credentials. Use only this root environment file; see [configuration](configuration.md) for settings and production templates.
2. Install dependencies and build the local identity image on a fresh checkout:

```sh
uv venv --python 3.12
uv pip install --python .venv/bin/python -r backend/requirements.txt
(cd frontend && bun install --frozen-lockfile)
podman build -f infrastructure/keycloak.Dockerfile -t localhost/droplet-keycloak:v2 .
```

3. Start the environment:

```sh
.venv/bin/python scripts/dev.py start
.venv/bin/python scripts/dev.py status
```

`start` starts the containers, applies Alembic migrations, then launches the API, frontend, worker and scheduler. It does not import all provider history or download map assets.

## Local services

```mermaid
flowchart LR
    Browser[Browser] --> UI[Frontend on 5173]
    UI --> API[API on 15000]
    Browser --> KC[Keycloak on 18080]
    API --> PG[PostGIS on 15432]
    API --> Redis[Redis on 16379]
    Jobs[Worker and scheduler] --> PG
    Jobs --> Redis
```

Ports bind to loopback. Infrastructure lives in [compose.yml](../compose.yml); application processes run on the host. The frontend proxy sends `/api` requests to the API. Logs, PID files and the Beat schedule are under `.local-data/dev/`.

```sh
curl http://127.0.0.1:15000/healthz
curl http://127.0.0.1:15000/readyz
.venv/bin/python scripts/dev.py stop
```

`stop` stops application processes and containers; it keeps named volumes and files. `status` reports host processes, not provider freshness or container health.

## Rootless Podman fallback

If direct Podman startup fails with a `newuidmap` permission error but the local Podman service socket works, use that socket:

```sh
CONTAINER_HOST="unix:///run/user/$(id -u)/podman/podman.sock" .venv/bin/python scripts/dev.py start
```

Use the same `CONTAINER_HOST` prefix for `stop` and direct Podman commands in that environment. This requires an already available local Podman service; it does not repair an absent service or permission setup.

## Import data

Load settings before direct Alembic or CLI commands; these commands do not automatically read `.env.local`.

```sh
set -a
. ./.env.local
set +a
.venv/bin/alembic upgrade head
.venv/bin/python -m backend.services.discovery_download .local-data/geography
.venv/bin/python -m backend.services.place_import .local-data/geography
.venv/bin/python -m backend.cli sync --source all
.venv/bin/python -m backend.cli status
```

The geographic commands download/import BKG data, not PMTiles. See [map setup](map-discovery.md) for the tile archive.

```sh
.venv/bin/python -m backend.cli backfill --source dwd --years 1
.venv/bin/python -m backend.cli backfill --source uba --years 1
.venv/bin/python -m backend.cli backfill --source pegelonline --years 1
```

Backfills accept 1–5 years. A timezone-qualified `--end` fixes the requested end. Rerunning an interrupted matching backfill resumes recorded windows. Requesting a year does not guarantee the provider can supply it: PEGELONLINE's adapter only fetches its recent window.

## Schedules and troubleshooting

Default schedules use Europe/Berlin: PEGELONLINE hourly at :15, UBA hourly at :35, DWD at 03:45 and 15:45. `DROPLET_<SOURCE>_SCHEDULE` overrides minute, hour and day-of-week fields. Restart the scheduler after changing a schedule. The launcher skips already running processes; stop/start is needed to reload their code or settings.

- Empty search: check the BKG import and PostGIS readiness.
- Blank basemap: check `GERMANY_PMTILES_PATH` and the archive; measurements are separate.
- Old readings: inspect CLI status, source-run logs and coverage. A manual UI refresh does not run an import.
- Failed sign-in: check Keycloak health, realm/client configuration and public issuer URL.
- Cache unavailable: city reads bypass Redis, but queued jobs still need the broker.

Keep PostgreSQL backups and Keycloak backups outside the service volumes. Restore into a separate database and verify it before replacing live data. Never reset volumes as a normal startup step. See [testing](testing.md) and the [migration runbook](../deploy/jarvis/README.md).

## Local files

`.local-data/maps/` holds the PMTiles archive. `.local-data/geography/` holds the two BKG import inputs (`GN250.csv` and `bkg-gem.json`). `.local-data/dev/` holds process state and logs. PostgreSQL and Keycloak data remain in their named container volumes.

`.local-backups/database/` holds earlier database snapshots named for the evidence, weather and geography migrations. Environment backups are separate. These ignored backups are recovery material; they are not needed to start the app.
