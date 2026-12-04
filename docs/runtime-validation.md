# Runtime validation — 4 December 2026

Checks were run on Jarvis against `optimized-v2`, followed by the approved public-site cutover. This initial validation preceded the merge into `main`; the former main release was subsequently preserved on `legacy` at `c8fa75fe` and the temporary trial stack retired. Worker repair commit: `befbede8`; auth verification commit: `064aa224`.

## Ingestion

| Source | Trigger | Berlin time | Duration | Processed observations | Result |
| --- | --- | --- | --- | --- | --- |
| pegelonline | Timer | 04:30:16–04:32:14 | 117.6 s | 319,337 | succeeded |
| uba | Timer | 04:35:02–04:35:28 | 26.7 s | 99,219 | succeeded |
| dwd | Manual start of installed service | 04:26:13–04:39:19 | 785.7 s | 448,349 | succeeded |

Counts describe processed/upserted observations, not exclusively new inserts. Partial/no-data station windows remain explicit and are compatible with a successful source run when no fetch/write failed. DWD checked all 2,179 active station/product combinations. Its twice-daily calendar was validated; this run was started manually rather than waiting until the afternoon schedule. River and air timer execution was observed without manual starts.

All three services exited successfully and removed their containers. All timers were active afterwards, user lingering was enabled, and no failed units remained. Installed unit verification included the Podman-generated dependencies.

During execution, sampled container memory was about 118 MB for air, 67 MB for rivers and 58 MB for weather. These are point-in-time Podman samples, not measured all-time peaks. Regular jobs are capped at 768 MiB and one CPU. There is no ingestion container/process between runs.

The earlier air check hit its 1.5 GiB cap while loading historical recovery rows and replaying months of windows. The repair excludes completed backfill rows from recent syncs, compacts historical recovery ranges in PostgreSQL, advances empty checked-through windows and shares calendar-day air requests. It retains failed-window recovery and explicit backfill resume.

## Idle container snapshot

At approximately 04:39 Berlin time, no ingestion containers were running:

| Public component | Podman memory sample |
| --- | --- |
| droplet-postgres | 168.6MB |
| droplet-backend | 82.54MB |
| droplet-auth | 60.54MB |
| droplet-frontend | 12.77MB |
| droplet-redis | 3.547MB |

The public components total approximately **328 MB** in this snapshot. The intentionally retained trial stack adds approximately **166 MB**, including Mailpit. These container measurements are not a whole-host RAM measurement or a sustained load test; operating-system caches and other Jarvis projects are separate.

PostgreSQL was verified with 30 maximum connections, 128 MiB shared buffers, 4 MiB work memory and 32 MiB maintenance memory. The API uses one process and a 2+1 connection pool; Better Auth uses a two-connection pool. Redis is a bounded 32 MiB read cache with persistence disabled.

## Authentication and application checks

- Full backend image suite: 109 tests, 12 conditional integration skips, no failures.
- Disposable PostGIS database: eight normalized-store tests and three map-summary checks passed, including checkpoint compaction, empty-window progress, revision/cache behavior and failed/resumed backfills. The disposable database was dropped afterwards.
- Frontend build, lint, auth configuration (4), localization (8) and history (3) checks passed; auth service TypeScript checks passed.
- Isolated trial integration: registration, session restoration, profile/password change, saved-place isolation, sign-out, CSRF, captured email recovery/change, reset-token reuse rejection and API-token revocation passed.
- Public HTTPS integration: account lifecycle, Secure/HttpOnly cookies, private API access, saved places and administrator authorization/session/audit/last-admin checks passed. Test accounts and their saved places are cleaned up.
- Public browser review: Darmstadt readings loaded, river timestamps advanced, air was current, and native sign-in/registration forms opened without the retired identity interface.
- Public probes: auth configuration 200 with `emailEnabled=false`; anonymous session 200/null; protected account endpoint 401; metric catalogue 200; PMTiles range request 206 with 16 returned bytes.

Your existing trial account was copied into the public auth tables with its password hash and administrator role; test/public sessions and issuers remain separate. Public outbound email is disabled. Mailpit verifies test workflows only and does not establish real inbox delivery.

## Retired runtime and limits

The old worker/scheduler and identity services, their Quadlets/configuration, unused identity/broker volumes and obsolete Droplet image tags were removed from Jarvis. The backend runtime image was checked to contain no Celery package. Current source, dependencies and operational documentation provide no alternative queue-worker runtime. Dated changelog entries remain historical records.

The existing observation database and geographic assets were retained. No production user population was migrated from the retired identity system. Database upgrade/restore compatibility helpers remain because current migrations and tests require them.

Provider publication delays still apply. The selected DWD archives can contain only the previous completed day's observations; this verification does not add a faster weather feed. Public email delivery/recovery alternatives, monitoring, long-duration load tests and merging into `main` remain separate work.
