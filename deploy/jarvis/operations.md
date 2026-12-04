# Jarvis operations

The optimized public runtime was activated on 4 December 2026 and subsequently merged into `main`. Better Auth and systemd ingestion jobs replace the retired identity and task-queue services. The previous main release is archived on `legacy` at `c8fa75fe`. The measurement database was retained.

## Files and services

- Source: `~/projects/droplet` on `main`.
- Production configuration: `~/services/config/droplet/{backend,auth,postgres}.env`.
- Maps and geography: `~/services/data/droplet/{maps,geography}`.
- Quadlets: `~/.config/containers/systemd/droplet-*`.
- Timers/templates: `~/.config/systemd/user/droplet-sync*` and `droplet-backfill@.service`.
- Persistent public containers: `droplet-{frontend,backend,auth,postgres,redis}`.
- Temporary job containers: `droplet-sync-<source>`; removed automatically after exit.

The temporary trial services and Mailpit were removed after merging. Public account emails remain disabled. The inactive test schema is retained, but no running service depends on it.

## Scheduled imports

```sh
systemctl --user list-timers --all 'droplet-sync*'
systemctl --user status droplet-sync@uba.service
journalctl --user -u droplet-sync@uba.service -n 50 --no-pager
systemctl --user start droplet-sync@uba.service
podman exec droplet-backend python -m backend.cli status --source uba
```

An inactive one-shot service with `Result=success` after completion is normal. Timers must remain active. Read the source-run result as well as the systemd exit status; provider gaps can leave old readings despite a successful import. For current observation timestamps, query the station API or inspect PostgreSQL. [Ingestion](../../docs/ingestion.md) explains schedules, locks, retries and recovery.

Systemd retries a failed job after ten minutes. To retry immediately, use `systemctl --user restart droplet-sync@<source>.service`. Do not launch parallel copies to bypass the source lock.

To inspect running-job resources:

```sh
podman stats --no-stream
podman ps --filter name=droplet-sync
```

No ingestion container should remain between jobs. The service's own `MemoryPeak` is not a measurement of the separate Podman container cgroup. PostgreSQL/cache memory is separate from ingestion memory.

## Historical imports

Initial one-year backfills completed by 30 November 2026. They are not enabled at boot. To request another backfill, run an explicit CLI command or start a backfill instance:

```sh
systemctl --user start droplet-backfill@dwd.service
journalctl --user -u droplet-backfill@dwd.service -f
```

The template first syncs recent readings, then resumes/requests a year of history. It retries failures after ten minutes; stop it to cancel. Do not enable completed initial backfills for automatic startup. For a fixed 1–5 year range, use `backend.cli backfill --source <source> --years <n> --end <offset-qualified-time>` in an appropriately configured job container. PEGELONLINE only exposes its available recent interval; unsupported history stays unavailable.

## Authentication

```sh
podman exec droplet-auth node -e "fetch('http://127.0.0.1:13000/readyz').then(async r=>{console.log(r.status,await r.text());if(!r.ok)process.exit(1)})"
curl -fsS https://droplet.oguzkabasakal.com/api/auth/config
curl -fsS https://droplet.oguzkabasakal.com/auth/get-session
```

An anonymous session returns null. A protected API request without a token returns 401. Account registration/login, session renewal, sign-out and private places should be checked together. Administrators open `/admin` directly; grant access using the bootstrap CLI only after creating the account. See [sign-in](../../docs/sign-in.md).

## Verification

```sh
podman ps --format '{{.Names}} {{.Status}}'
podman exec droplet-backend python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:5000/readyz').status)"
curl -fsS https://droplet.oguzkabasakal.com/api/v1/metrics
curl -fsS 'https://droplet.oguzkabasakal.com/api/discovery/search?q=Darmstadt'
curl -fsS -H 'Range: bytes=0-15' -D - https://droplet.oguzkabasakal.com/api/discovery/basemap.pmtiles
```

The archive request must return 206. Check city selection, source inspection, Trends, registration/sign-in, saved places and account editing in the browser. Refresh reloads stored data; it does not fetch UBA/DWD/river data on demand. Check provider publication times before treating a dated measurement as an importer failure.

The 4 December verification exercised the full backend suite, isolated PostGIS regressions, test-email account recovery and public HTTPS account/admin workflows. Exact sampled resources and job outcomes are recorded in [runtime validation](../../docs/runtime-validation.md). [Testing](../../docs/testing.md) provides reproducible test commands.

## Popular-city cache

The two-minute `droplet-cache-warm.timer` runs a short-lived container and is also triggered after successful ingestion. Use `podman exec droplet-backend python -m backend.cli cache-status` to inspect the selected 20 municipalities, visit counts and Redis memory/evictions. See [caching operations and tests](../../docs/caching.md#operations-and-verification).
