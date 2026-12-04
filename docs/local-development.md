# Local development

Run commands from the repository root unless shown otherwise. The launcher requires Linux, a systemd user manager, Python 3.12, Node 24, Bun, Vite+ (`vp` on PATH), Podman and a compatible Compose provider. It uses `/proc` start ticks to identify its host processes.

## Setup

Create `.env.local` from [.env.example](../.env.example). Set a private database password, matching database URLs and a random auth secret of at least 32 characters. Keep the local origin consistently `http://localhost:5173` in auth/CORS settings.

```sh
uv venv --python 3.12
uv pip install --python .venv/bin/python -r backend/requirements.txt
(cd frontend && bun install --frozen-lockfile)
(cd auth && bun install --frozen-lockfile)
.venv/bin/python scripts/dev.py start
.venv/bin/python scripts/dev.py status
```

The launcher starts PostgreSQL and Redis, applies Alembic and Better Auth migrations, starts the API/auth/frontend host processes and installs transient user timers. It does not download map assets or request national history automatically.

## Services

```mermaid
flowchart LR
    Browser --> UI[Frontend 5173]
    UI --> API[FastAPI 15000]
    UI --> Auth[Better Auth 13000]
    API --> PG[PostGIS 15432]
    Auth --> PG
    API --> Redis[Cache 16379]
    Timer[Systemd timers] --> Job[Short-lived CLI process]
    Job --> PG
    Job --> Providers[Official providers]
```

Infrastructure ports bind to loopback in [compose.yml](../compose.yml). Vite proxies `/api` and `/auth` to their host services. Logs and PID files are under `.local-data/dev/`; ingestion logs are in the user journal. There is no resident ingestion process.

```sh
curl http://127.0.0.1:15000/readyz
curl http://127.0.0.1:13000/readyz
systemctl --user list-timers --all 'droplet-dev-sync*'
journalctl --user -u droplet-dev-sync-uba.service -n 40 --no-pager
.venv/bin/python scripts/dev.py stop
```

`stop` stops timers, active jobs, host services and infrastructure without deleting volumes. Stop/start reloads code and environment changes; `start` skips already running host services/timers. Local transient timers are recreated by `start` after reboot; production uses persistent installed unit files.

If rootless Podman startup fails with `newuidmap` errors but an existing local Podman socket is usable, prefix commands with `CONTAINER_HOST="unix:///run/user/$(id -u)/podman/podman.sock"`. Use the same setting for stop and direct infrastructure commands; it does not create or repair the Podman service.

## Import geography and readings

For Alembic and geography commands, export `.env.local` first. The CLI also accepts an explicit environment file before the subcommand:

```sh
set -a
. ./.env.local
set +a
.venv/bin/alembic upgrade head
.venv/bin/python -m backend.services.discovery_download .local-data/geography
.venv/bin/python -m backend.services.place_import .local-data/geography
.venv/bin/python -m backend.cli --env-file .env.local sync --source all
.venv/bin/python -m backend.cli --env-file .env.local status
```

The geography commands import BKG data, not PMTiles. See [map setup](map-discovery.md). Historical imports are explicit:

```sh
.venv/bin/python -m backend.cli --env-file .env.local backfill --source dwd --years 1
.venv/bin/python -m backend.cli --env-file .env.local backfill --source uba --years 1
```

Backfills accept 1–5 years and an optional timezone-qualified `--end`. Matching interrupted backfills resume committed ranges. Provider history limits and missing observations remain explicit.

## Schedules and troubleshooting

See [ingestion](ingestion.md) for the 15-minute river/air cadence and twice-daily DWD archive checks. `DROPLET_<SOURCE>_SCHEDULE` overrides minute/hour/weekday fields in Europe/Berlin. Restart the launcher after changing them.

- Empty search: check the BKG import and PostGIS readiness.
- Blank basemap: check `GERMANY_PMTILES_PATH` and archive readability.
- Old readings: inspect source runs, timer status and provider publication timestamps. UI Refresh does not run an import.
- Failed sign-in: check auth readiness, migrations, issuer/JWKS settings and a consistent browser origin.
- Unavailable recovery/email change: configure SMTP and sender, then enable the API email capability flag. Real delivery remains optional.
- Redis outage: city reads fall back to PostgreSQL; jobs continue without Redis.

`.local-data/maps/` holds PMTiles; `.local-data/geography/` holds GN250/VG250 inputs; `.local-data/dev/` holds host state/logs. PostgreSQL's named volume stores both auth and application data. Keep verified database backups outside service volumes; restore into a separate database before replacing live data. See [testing](testing.md) and [deployment](../deploy/jarvis/README.md).
