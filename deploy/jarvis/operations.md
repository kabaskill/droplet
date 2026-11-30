# Jarvis operations

Droplet 0.2.0 was deployed on 29 November 2026. The measurement database and Redis were replaced with fresh volumes at the owner's request, without creating a database backup. Keycloak accounts were preserved. Caddy and Cloudflare routing were retained.

## Files and services

- Project: `~/projects/droplet`.
- Configuration: `~/services/config/droplet/{backend,postgres,keycloak}.env`.
- Maps and import inputs: `~/services/data/droplet/{maps,geography}`.
- Build logs: `~/services/data/droplet/operations`.
- Podman Quadlets: `~/.config/containers/systemd/droplet-*`.
- Backfill unit: `~/.config/systemd/user/droplet-backfill@.service`.

The source checkout is `~/projects/droplet`; `~/services/` holds configuration, persistent assets and operation logs. There is no second application checkout under `services`.

The backend, frontend and Keycloak images use the `0.2.0` tag. PostgreSQL uses PostGIS 16; Redis supports the cache and Celery broker. Containers share the existing `projects` network. The regular scheduler imports recent readings on the configured source schedules.

## Initial backfills

All three initial source backfills completed successfully by 30 November 2026. Their services are now disabled. A cleanup error caused redundant reruns after successful container removal; the service now uses `podman stop --ignore` so an already-removed container does not trigger a retry. The regular worker and scheduler remain active.

Each source service first imports recent readings, then requests one year of history. Jobs run independently of SSH, retry failures after ten minutes and resume committed backfill windows. PEGELONLINE only supplies its available recent window, approximately 31 days. Upstream gaps remain missing data.

```sh
systemctl --user status droplet-backfill@{pegelonline,dwd,uba}.service
journalctl --user -u droplet-backfill@dwd.service -f
podman exec droplet-backend python -m backend.cli status
```

After a source finishes successfully, disable its initial backfill service so a later reboot does not request another year. Keep the regular worker and scheduler running.

```sh
systemctl --user disable droplet-backfill@dwd.service
```

To resume a failed source immediately:

```sh
systemctl --user restart droplet-backfill@dwd.service
```

To install the backfill template on another deployment, copy `systemd/droplet-backfill@.service` to `~/.config/systemd/user/`, run `systemctl --user daemon-reload`, then enable the selected source instances. The template expects the service names, network and environment paths above.

## Verification

```sh
podman ps --format '{{.Names}} {{.Status}}'
podman exec droplet-backend python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:5000/readyz').status)"
curl -fsS https://droplet.oguzkabasakal.com/api/auth/config
curl -fsS https://droplet.oguzkabasakal.com/api/v1/coverage
curl -fsS -H 'Range: bytes=0-15' -D - https://droplet.oguzkabasakal.com/api/discovery/basemap.pmtiles
```

The archive request should return `206`. Check search, a city's readings, Trends and email sign-in in the browser. The initial backfills are complete. For any later import, inspect its source-run status; container health alone does not prove completion.

A future database reset requires an explicit decision to discard data. Normal image updates keep volumes and run Alembic migrations. See the [deployment guide](README.md) for upgrades that preserve data.
