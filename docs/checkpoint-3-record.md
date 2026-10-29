# Checkpoint 3 — local verification and stop

29 October 2026. User authorized checkpoint 3 and continuation after usage-limit interruptions. Completed locally; stop before checkpoint 4. No push, PR, deployment or Jarvis access/change.

## Delivered

- Additive migration 003, source entities/series independent of discovery regions, typed immutable evidence revisions, audit hashes/flags, staged dataset releases and versioned place associations. Existing accounts, saved/default IDs and compatibility history survive.
- Separate gauge/rainfall jobs with bounded retries/time limits and independent PostgreSQL locks; persisted check/failure status, validation quarantine and operator diagnostics.
- Versioned Redis view caches, transaction-bound invalidation, per-request freshness evaluation, database fallback, private scope separation and coordinated frontend query keys.
- [Operational policies and limitations](environment-foundation.md), [local startup and recovery procedures](local-development.md), and a repeatable PostgreSQL rehearsal script.

The initial tree was clean after checkpoint 2 (`e5d9781d`). No dependency version or deployment configuration was changed by this checkpoint. Future source tables contain no imported data. Map/tier/source-rights decisions remain at their planned gates.

## Automated checks

Commands from the repository root, except frontend checks:

```sh
/tmp/droplet-checkpoint-1-py312/bin/python -m unittest discover -s backend/tests -q
# frontend/
node node_modules/eslint/bin/eslint.js .
node node_modules/typescript/bin/tsc -b --pretty false
node tests/i18n.test.ts
node node_modules/vite/bin/vite.js build
```

Results: **72 backend tests pass**, including 28 foundation tests; **8 localization tests pass**; frontend lint, type checking and production build pass. After the final finding-envelope and batched history-reference changes, the affected foundation suite passed again and the live response was checked. The history test also verifies that database query counts do not grow per reading. Vite's existing bundle-size warning remains (649.70 kB entry chunk, 213.54 kB gzip), as does Node's module-register deprecation warning. No threshold was relaxed.

Coverage includes real zero versus absent/invalid values, timezone/future rejection, complete precipitation windows and duplicate conflicts, provisional flags, corrections/reversions, idempotency, datum/geometry changes, invalid comparison baselines, ambiguous associations, immutable history references, raw expiry without typed-evidence loss, release-validation failure, cache generation rollback/commit, expiry/stale transitions, contract/namespace changes, query/user isolation, Redis failure and independent refresh locks. Fixtures stay in test databases.

## PostgreSQL and recovery evidence

The existing isolated Podman project and persistent volumes were reused. An interruption/reboot removed the temporary Python environment and `/tmp` verification artifacts, but preserved PostgreSQL, Redis and Keycloak data. Python 3.12.16 was recreated with the documented `uv` commands and pinned `backend/requirements.txt`. Containers were restarted without resets or pruning.

Initial migration 003 preserved the original 15 gauge and 16 rainfall observations and saved/default Bavaria link. The original pre-upgrade backup was restored and exercised before the interruption. The final repeatable rehearsal used a fresh restored snapshot, removed only its additive foundation to obtain a baseline-shaped clone, then ran `backend.tests.verify_environment_postgres.verify()`:

- Migration applied twice with no duplicate evidence; normalized baseline observations and saved/default links were unchanged.
- Rollback removed the foundation and marker 003 while retaining the two prior markers and baseline/user data; forward migration succeeded again.
- Separate PostgreSQL connections excluded a second same-product refresh while allowing the other product; locks released afterward.
- Concurrent writers produced one compatibility observation and two serialized immutable revisions. Synthetic values remain only in isolated rehearsal clones, including `droplet_checkpoint3_final_restore`, never the app database.
- Namespace rotation changed cache identity without deleting measurements.

Private backups now survive reboot under ignored `.local-backups/checkpoint-3/`: `after.dump` (snapshot before the final refresh), `rehearsal-baseline.dump` (baseline-shaped clone), and `final.dump` (final app snapshot). Directories are mode 0700 and dumps 0600. `final.dump` was restored into `droplet_checkpoint3_snapshot_restore`; **every row of every table matched** the primary database before rotating the clone's cache namespace. The app remains connected to the original `droplet` database. No existing database or volume was deleted. Old rehearsal clones remain isolated.

Final app database: **45 gauge observations, 32 rainfall windows, 77 evidence revisions, zero validation issues**, and the original one saved/default Bavaria place. Keycloak sign-in was verified against the retained identity volume; identity-provider disaster recovery is not claimed by the PostgreSQL restore test.

## Live jobs, cache and interface

Two real Celery prefork tasks ran concurrently on an isolated `checkpoint3` queue. The final run at approximately 17:51 Europe/Berlin accepted 15 gauge records and 16 rainfall records with no validation failures. Gauge status is partial because Thüringen has no verified catalogue gauge; rainfall succeeded for all 16 places. Re-importing unchanged rainfall created no duplicate revisions. These are the existing sources and coverage, not checkpoint-4 expansion. The temporary worker was shut down after completion; no beat scheduler remains active.

Live API checks confirmed overview cache miss then hit; metadata and recent history returned 200; anonymous details/history/saved-place requests returned 401. Stopping only the isolated Redis container produced HTTP 200 with `meta.cache.status=bypass` and unchanged dated gauge/rain evidence. Redis was restarted and cache miss/hit behavior verified again. The final API emits place, association, revision, view/interpretation and validity metadata on findings.

Browser checks covered German and English observations/history, appropriate last-known wording while the old gauge aged beyond two hours, a newly refreshed current reading, local Keycloak sign-in, retained saved/default Bavaria, authenticated seven-day history, and sign-out returning to guest access. The selected overview and chart were visually checked at the existing browser viewport; this was a compatibility check, not a new interface/layout rollout. Canonical numbers stayed the same across languages. No new visible text was introduced.

## Handoff

The API (`127.0.0.1:15000`), Vite (`localhost:5173`) and PostgreSQL/Redis/Keycloak containers are running for review. Use [local startup/recovery](local-development.md) after a reboot; the Python environment under `/tmp` may need recreation. Normal source refreshing requires deliberately starting the documented worker and scheduler.

The foundation deliberately retains compact typed revisions while expiring original source records after 30 days. Historical backfill cannot recover old raw payloads or fully historic station metadata. Current refresh checks the latest fetched evidence; systematic older correction rechecks and the new source validators remain source-checkpoint work. Future source policies are defined, but their jobs/importers/UI are not implemented. The new finding contract is additive; using it in the redesigned interface belongs to checkpoint 4.

Checkpoint 4 is next: PEGELONLINE/DWD expansion through the full EN/DE interface. Do not start it until instructed. The checkpoint-3 commit hash is recorded in the handoff response rather than self-referencing this file.
