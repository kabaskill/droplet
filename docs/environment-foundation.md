# Environmental foundation — checkpoint 3

Checkpoint 4 implementation update: [measured water/weather](measured-water-weather.md) records the enabled temperature/discharge products, expanded gauge coverage, current view/cache contracts and operating limits. The original checkpoint decisions below remain historical context.

Implemented locally on 29 October 2026. This is the compatibility foundation for the [implementation plan](implementation-plan.md), not the source expansion or new overview interface. Verification is in [checkpoint 3](checkpoint-3-record.md). The existing 16 discovery areas, 15 reviewed gauges and rainfall selection remain unchanged.

## Data and provenance

Migration `003_environment_evidence` adds separate environment tables. It preserves the measured-water/rainfall tables, account subjects, saved/default-place IDs and legacy tables. Existing measurements receive typed revision records with `unknown` quality, `legacy_import` audit basis and no invented original payload. The migration is transactional and serialized with a PostgreSQL advisory lock; running it again is harmless.

Source entities use `pegelonline:<station UUID>` or `dwd:<station ID>`, independent of discovery areas. Series identity hashes the entity, product, parameter, unit, statistic and configuration, including coordinates and gauge datum. Datum or location changes split series. Gauge reference values belong to immutable revisions. Compatibility rows link to their current revision; repeated identical imports reuse it. Corrections and reversions append numbered revisions with `supersedes`, keeping the previous typed values. The short persistence transaction serializes concurrent writers.

Separate typed tables hold gauge readings and complete rainfall windows. Empty extension tables define boundaries for temperature, air averaging windows, soil models/depths, annual bathing assessments, water-quality samples/censoring and reported exceedances. They are not enabled integrations: their source validators, exact field mappings, release importers and user journeys belong to checkpoints 4 and 6. Dataset releases can be staged idempotently by content hash and schema version; promotion validates before replacing the active release in one transaction. Failed validation keeps the previous active release.

Current gauge imports retain the selected station record, condition flags and source URL. Current rainfall imports retain the 24 selected hourly source rows, original timestamps and QN_8 flags. Recent rainfall remains provisional; gauge condition flags are not treated as a quality certification. Normalization rejects non-finite/boolean values, invalid coordinates, missing identity, naive/future timestamps beyond five minutes, negative rainfall and incomplete windows. A conflicting duplicate hour cannot be repaired by a third duplicate. Rejections record product/place/run, a record hash and a reason without discarding healthy records from the other topic.

Original records are bounded to 64 KiB per import and retained for 30 days. Typed revisions, hashes, source flags, references, series metadata and release records are retained independently; they are not deleted by observation retention. Diagnostics flag approximate raw JSON storage above 2 GiB; this is an operator warning, not an automatic quota or deletion policy. Whole upstream ZIP archives are not retained by the existing adapters. After raw expiry, typed findings remain reproducible, but re-running a different normalization against the original record requires an external archived copy. Historical gauge backfill honestly identifies its use of current station metadata; historical rainfall backfill and old observations cannot recover raw evidence that was never stored.

## Places and interpretation

Places distinguish cities from discovery areas, with aliases preserving current state IDs. Versioned associations retain match method, scope, distance, evidence reference, candidate IDs and verified/ambiguous/unavailable/retired state. The initial links describe individual stations: a reviewed gauge catalogue match, or a representative rainfall station within the existing 50 km limit. They do not assert uniform city/state conditions. Missing or ambiguous matches suppress new findings; saved places remain intact.

The pipeline separates source retrieval/normalization, canonical validation, persistence/revisions, interpretation and API assembly. The additive finding codes are `gauge.reading`, `gauge.reference_comparison`, `gauge.change` and `weather.precipitation_window`. Each carries canonical parameters, place/association/revision references, quality, versions, evaluation time and a validity boundary. MW remains the published historical mean, never a low-water threshold. Tidal gauges do not produce the non-tidal reference finding. Change requires a compatible series and datum effective at both readings, with a baseline nearest 24 hours earlier within ±1 hour; ties select the earlier reading. A combined overview sentence and UI ordering remain checkpoint 4 work.

Availability notices remain separate from findings. A failed check can coexist with still-current evidence. Observation/window time, retrieval success/failure and response build time remain separate. The old API fields and EN/DE interface continue to work; the new canonical findings are available for the next interface slice without introducing untranslated visible text.

## Jobs, policies and bounded queries

| Active product | Check schedule | Freshness | Retention and corrections |
| --- | --- | --- | --- |
| PEGELONLINE W | Every 30 minutes, configurable with `WATER_REFRESH_INTERVAL_MINUTES` | Current through exactly 2 hours after observation | Compatibility history 395 days; latest fetched record is rechecked and can revise the same instant |
| DWD rolling 24-hour precipitation | Every 86,400 seconds, configurable with `RAINFALL_REFRESH_INTERVAL_SECONDS`; daily publication differs from hourly sampling | Current through exactly 36 hours after window end | Compatibility history 395 days; complete latest window is rechecked; rolling totals are never summed |

`WATER_OBSERVATION_RETENTION_DAYS` and `RAINFALL_OBSERVATION_RETENTION_DAYS` independently override compatibility-row retention. Values at or below zero disable that deletion. Neither applies to typed audit revisions or future reports. Normal refresh does not systematically discover corrections to older timestamps; historical correction rechecks must be added with the corresponding source expansion. Explicit backfill preserves existing rows and does not overwrite them as a correction mechanism.

Each product has its own Celery task, PostgreSQL session advisory lock and persisted run/check status. A duplicate refresh exits as `already_running`; the other product can proceed. HTTP GETs have an 8-second request timeout, at most two retries and bounded backoff; Retry-After cannot create an unbounded delay. Celery prefork enforces gauge soft/hard limits of 300/330 seconds and rainfall limits of 1,200/1,230 seconds. A process crash releases its lock; the next acquired run marks any unfinished predecessor `interrupted`. A database outage can prevent recording a final failure until recovery. SQLite locking is only a single-process test fallback. The manual compatibility wrapper calls the jobs synchronously; Celery hard limits require running the actual independent tasks in a worker.

Source-family policy defaults for later slices are defined here, but no jobs for them are enabled:

| Future product | Starting policy to validate in its source checkpoint |
| --- | --- |
| DWD temperature recent archive | Daily checks, 36-hour evidence-age limit for the selected daily-published hourly product; own station match and timestamp |
| UBA confirmed hourly pollutants | Hourly checks, 3-hour evidence-age limit, daily metadata check; recheck the previous seven days daily for corrections; daily/rolling official assessments require a separately verified window policy |
| EEA / drinking-water reports | Weekly release metadata/content checks when access permits; validate changed content before promotion; retain all imported versions; show reporting year and check status, never live freshness |
| UFZ selected daily model | Daily checks only after rights/access validation; 48-hour product-age budget, distinct model/depth/reference versions |

For later file importers, start with a 100 MiB per-file download cap and 2 GiB retained raw-artifact budget. Exceeding either stops the affected import for operator review while retaining the active release; it must not silently evict report versions. These limits and source-specific correction checks must be enforced and tested when those importers are implemented. They do not change source rights/access gates or claim that all future product schemas are verified.

Existing query limits remain: guests get the latest 24 hours with no historical offsets; signed-in users get at most 31 days of hourly buckets or 366 days of daily buckets, restricted to past ranges. Default moving end times are rounded down to the minute and returned explicitly, so the newest minute may not appear until the next refresh. Gauge buckets expose first/last/min/max/count within a compatible series and evidence references, fetched in batches rather than per reading. Rainfall buckets select the last complete rolling window, never add overlapping totals. No new export endpoint is added; checkpoint 7 must apply these bounds (or a separately reviewed limit) to exports.

## Cache and access contracts

Contract versions are `environment/1`, `water-compatible/2`, `measured-findings/1` and normalization `measured/2`. The new Redis prefix is `droplet:environment:`. Keys include API/view/interpretation versions, database namespace and generation, view/place/query range and public or subject-specific scope. Responses contain canonical data, so locale is absent. Protected routes authenticate before reading the cache; all water responses retain `private, no-store` and `Vary: Authorization`. Saved-place responses are read directly by subject.

Overview, map, metadata, details and history use a 60-second cache. Database generation increments transactionally after imports/corrections, association changes, release promotions and source-check updates. Rolled-back changes cannot invalidate committed state. A rule/view change bumps its version constant. Direct metadata edits outside repository helpers must also call `invalidate()` in the same transaction. Broad generation invalidation is deliberate at the current small coverage; it can become product-specific if measured load justifies it.

Freshness and findings are re-evaluated on every overview/map/details response, including cache hits. Cache expiry never resets observation age or a source's last success. Redis failures bypass to PostgreSQL with short connection/read timeouts. A restored database must rotate its cache namespace before serving traffic, even when Redis was retained. Frontend query keys include the view version, refetch every minute, and cancel/remove account/history queries when identity or authentication status changes. Future capability changes must join that scope when checkpoint 7 introduces them.

## Operator diagnostics

From the repository root, with the existing private `.env.local`:

```sh
/tmp/droplet-checkpoint-1-py312/bin/python -m backend.services.environment_diagnostics
```

The output includes recent runs, last check/success/failure per product/place, evidence age, validation count, approximate raw size and Redis reachability/entry count. Per-response `meta.cache` reports miss/hit/bypass, build time and generation. Diagnostics are a local operator command, not a public or professional-tier feature. Recovery procedures are in [local development](local-development.md#checkpoint-3-backup-restore-and-rollback).
