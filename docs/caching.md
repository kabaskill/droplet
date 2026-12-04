# Public city caching

Redis holds public, disposable city snapshots and map badges. PostgreSQL owns measurements, invalidation versions and daily municipality visit totals. Auth sessions, credentials, saved places and ingestion queues are not stored in Redis. Redis stays bounded at 32 MiB with `allkeys-lru`, without disk persistence. The API continues to read PostgreSQL when Redis is unavailable.

## Warm set and visits

A two-minute systemd timer starts a temporary `droplet-cache-warm` container; the process exits after checking 20 municipalities. Successful ingestion/backfill jobs also request a run. systemd coalesces overlapping starts. Snapshots are rebuilt when invalidated or within three minutes of expiry. There is no resident cache worker. The local launcher installs an equivalent transient timer.

The initial set uses the [Deutscher Städtetag population ranking at 31 December 2025](https://www.staedtetag.de/files/dst/docs/Wir-ueber-uns/Statistik-der-Staedte/2026/1-abc-311225.pdf): Berlin, Hamburg, München, Köln, Frankfurt am Main, Düsseldorf, Leipzig, Stuttgart, Dortmund, Essen, Bremen, Dresden, Hannover, Nürnberg, Duisburg, Bochum, Wuppertal, Bielefeld, Bonn and Mannheim. The seed definition lives in `backend/cache/popularity.py`. GN250 settlement population is unsuitable for ranking municipality totals. Seeds resolve by municipality AGS, preferring the named city; Wuppertal currently resolves to its imported Elberfeld point. Smaller places and districts remain searchable and retain their own read-through snapshots.

Opening/selecting a city on Explore or Trends submits an optional `POST /api/discovery/locations/{id}/visit`. The browser reuses a random sessionStorage UUID. Redis atomically accepts at most one visit per session/municipality/UTC day and 100 municipalities per session/day. Polls, refreshes, metadata requests and warmer reads never submit visits. District visits contribute to their municipality's AGS.

Municipalities with at least three counted visits over the current UTC date and previous six dates rank by visits descending, with AGS as a deterministic tie breaker. The population list fills remaining positions to 20. Cities drop out as demand ages out. Selection is reevaluated each warmer run. Daily totals persist in PostgreSQL for 30 days; no session IDs, account IDs or IP addresses are saved there. Redis deduplication keys contain hashed, day-scoped session identifiers and expire after 25 hours. These are approximate demand counts, not unique-person analytics: clearing session storage, Redis restarts/eviction and automated requests can affect them. Redis failures skip analytics without interrupting city selection.

## Snapshot consistency

All topic views share one bundle per place/release/contract. Station payloads are stored once; topic rankings retain station IDs and preserve the existing response contract. Responses recalculate ages and pollutant freshness on every hit. Source-run/provider-check status remains a live database query. The maximum lifetime is ten minutes, shortened to the next freshness transition among all candidate stations, including candidates outside the displayed top 30. Expired or version-mismatched data is never accepted as a cache hit.

The version includes the restore namespace, global geography/view generation and a fingerprint of active nearby station IDs and their revisions within 150 km. Inserts, corrections, withdrawals and meaningful station metadata changes invalidate affected cities. Unchanged catalogue checks and observations leave revisions unchanged. Station membership in the fingerprint handles additions, deactivation and moves without sum collisions. Geographic imports/global view changes and restore namespace rotation still invalidate their entire scope. Map badge envelopes validate the same nearby fingerprint and keep their shorter, at-most-60-second TTL.

A Redis `SET NX PX` lease coordinates each city build. Other requests wait up to three seconds for a published snapshot; a slow/unavailable builder causes a PostgreSQL fallback without competing publication. Warmers skip in-flight builds. Publishing and releasing use atomic token comparisons: a builder with an expired/evicted lease cannot overwrite or unlock a successor. A final PostgreSQL version check prevents a build spanning an import commit from being cached under its earlier version. A subsequent read always checks the current version. Leases expire after 30 seconds if a process crashes; Redis outages/eviction make coordination best effort, while database fallback preserves availability.

## Operations and verification

```sh
systemctl --user status droplet-cache-warm.timer
journalctl --user -u droplet-cache-warm.service -n 60 --no-pager
podman exec droplet-backend python -m backend.cli cache-status
systemctl --user start droplet-cache-warm.service
```

`cache-status` reports the selected cities, seven-date counts, unresolved AGS values, Redis memory and evictions. Warmer output reports each municipality's place ID, visit count and `hit`, `miss`, `busy` or `bypass`. API responses retain `meta.cache`. Redis command-level hits include version-mismatched envelopes, so they are not application hit-rate measurements. Compare timings at the API and use eviction counts to decide whether to increase the memory budget.

The new table requires Alembic `0005_city_visits` before starting the updated backend. Install both warmer units and enable `droplet-cache-warm.timer`. Stopping Redis does not stop the API; it bypasses snapshots and visits. Do not flush Redis during a deployment. Existing envelopes expire naturally.

Tests in `test_city_cache.py` cover selection policy, concurrent cold requests, refresh-ahead, lease ownership, failed builds and version changes during builds. `test_platform_postgres.py` covers no-op catalogue checks, spatial membership/metadata invalidation, visit deduplication, demand expiry and shared topic snapshots. Set `DROPLET_TEST_DATABASE_URL` and `DROPLET_TEST_REDIS_URL` to isolated PostgreSQL/Redis instances for integration checks. Frontend visit handling is checked with `bun run test:cache`.
