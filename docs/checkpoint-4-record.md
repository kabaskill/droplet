# Checkpoint 4 — measured water and weather expansion

Completed locally on 29 October 2026, on `main` after checkpoint-3 commit `856db465`. The user authorized checkpoint 4 and continuation after interruption. Stop here for usability review; checkpoint 5, map selection and additional providers have not started. No Jarvis access/change, push, PR, image publication or deployment occurred.

## Delivered

- Up to four nearby same-river gauges plus the reviewed primary, optional Q with independent timestamps, and published MNW/MW/MHW reference periods.
- DWD provisional hourly temperature at 2 m, with bounded correction overlap, station scope, retained raw row/quality flags and typed revisions.
- Three overview slots, English/German topic details, independent measurements, source/quality explanations, gauge selection and measured charts. Public source facts remain available; longer histories still require sign-in.
- Migration 004 and evidence-preserving rollback, topic cache counters, and source fixtures with deterministic edge tests. Existing map, accounts, saved/default places and measured history remain intact.

The [operating policies](measured-water-weather.md) specify coverage, cadence, age thresholds, retention, attribution, query limits and known gaps. [Local development](local-development.md) contains startup and recovery commands.

## Verification

| Check | Result |
| --- | --- |
| Backend `python -m unittest discover -s backend/tests -q` | 88 passed |
| Frontend `tsc -b --pretty false`, ESLint, Vite build | Passed |
| `node tests/i18n.test.ts` | 8 passed |
| Live independent Celery jobs, temporary `checkpoint4` queue | Water partial only for the expected missing Thüringen gauge; rainfall and temperature succeeded; zero rejected records |
| Real PostgreSQL → API → Redis → interface | Bavaria cached overview has three findings; Thüringen has two weather findings and unavailable water; RAUNHEIM cached gauge has current W/Q |
| PostgreSQL upgrade twice from checkpoint-3 backup | All existing non-version rows preserved |
| Post-import dump/restore | All 29 tables equal row-for-row to the primary |
| Rollback → actual checkpoint-3 migration → re-upgrade twice | All non-version rows retained, namespace changed, markers restored |

Frontend build retains the existing Node module-registration deprecation and >500 kB bundle warnings (built JS approximately 666 kB, 219 kB gzip). No threshold was changed to hide them.

Recorded-source tests cover Q's own unit/time, absent/invalid/non-finite/negative Q while W survives, real zero, idempotency and corrections, hourly temperature UTC/provisional flags, missing humidity, negative/zero temperature, missing sentinel, conflicting hours, future records, same-river/radius checks, station changes with separate historical series, low/high reference selection, stale suppression, mixed source failure, independent success clocks, cache invalidation and public/authenticated route boundaries. Existing foundation tests continue to cover concurrency, private isolation, Redis failure, datum changes and correction semantics. High/stale states use deterministic isolated tests; they were not injected into the live database.

Browser checks used the actual local API and real persisted records in English and German:

- Bavaria's three findings, independent timestamps, provisional labels, no Q at Passau, source links and reference periods; additional-gauge selection leaves the discovery place unchanged.
- Hesse low-water overview; RAUNHEIM detail shows 122 cm at 22:45 and 134 m³/s at 22:15 on 29 October, with its discharge chart. German localization preserves selected gauge and metric.
- Thüringen's missing water alongside measured rainfall and temperature, with topic panels and no fabricated gauge.
- 390×844 mobile and 1440×900 desktop screenshots inspected; body/viewport widths match with no horizontal overflow. German weather details/chart controls fit the narrow layout.
- Existing local Keycloak test account signs in, opens seven-day temperature history (48 actual points), and still has Bavaria saved/default. English/German charts use the same evidence. Sign-out returns to guest state. No console errors were captured.

The browser was returned to the normal viewport, signed out, with Bavaria ready for review. API/Vite and the isolated PostgreSQL/Redis/Keycloak containers remain running. The temporary worker was stopped after the jobs; beat was not left running. Values will age honestly unless a manual refresh or worker/beat is started.

## Live import and recovery evidence

The first expansion import accepted 15 primary W records, 58 gauge/place records, 15 Q records, 16 rainfall records and 732 hourly temperature records. Counts are source-dependent and not guaranteed future coverage. Water run `accepted` counts primary records; expanded counts are returned separately by the task.

The post-import snapshot contains:

| Data | Rows |
| --- | ---: |
| Compatibility water / rainfall | 60 / 32 |
| Typed gauge / rainfall / discharge / temperature revisions | 103 / 32 / 15 / 732 |
| Total evidence revisions | 882 |
| Verified gauge/place links | 58 |
| Source checks / validation issues | 48 / 0 |
| Saved places | 1, still the Bavaria default |
| Schema versions | 4 |

Other future-provider typed tables remain empty. The pre-upgrade backup has 77 evidence revisions (45 gauge, 32 rainfall) and the saved/default place. No original rows were deleted by the upgrade.

Private backups are under ignored `.local-backups/checkpoint-4/` (directory mode 0700, dumps 0600). These PostgreSQL dumps do not back up Keycloak's separate volume; the retained local identity was verified through sign-in, not an identity-provider disaster recovery test. Rehearsal clones remain available and the app still points at `droplet`.

Commands used for the two fresh clones (choose new names/files on repetition):

```sh
podman exec droplet-checkpoint-local-postgres-1 createdb -U droplet droplet_checkpoint4_upgrade_restore
podman exec -i droplet-checkpoint-local-postgres-1 pg_restore -U droplet -d droplet_checkpoint4_upgrade_restore --no-owner --exit-on-error < .local-backups/checkpoint-4/before.dump
umask 077
podman exec droplet-checkpoint-local-postgres-1 pg_dump -U droplet -d droplet -Fc > .local-backups/checkpoint-4/final.dump
podman exec droplet-checkpoint-local-postgres-1 createdb -U droplet droplet_checkpoint4_snapshot_restore
podman exec -i droplet-checkpoint-local-postgres-1 pg_restore -U droplet -d droplet_checkpoint4_snapshot_restore --no-owner --exit-on-error < .local-backups/checkpoint-4/final.dump
```

Verification selected clone URLs with SQLAlchemy `make_url(...).set(database=...)`, without printing credentials. It compared sorted full row tuples for every table, applying `migrate_water_schema()` twice to the upgrade clone. The final clone matched every primary table before rollback. `rollback_weather()` changed only version/namespace rows; the migration function extracted by `git show 856db465:backend/models/water_migrations.py` accepted that schema, and two forward migrations restored marker 004 without changing evidence/user rows. Production and the local primary were never rolled back or restored over.

## Stop and remaining limits

Coverage is individual stations near the existing discovery points, not all of Germany. Q is optional, Thüringen water remains unavailable, and temperature is a daily-published recent archive with a 48-hour import overlap, not a full historical import. Raw source records expire after 30 days while typed revisions remain. The old map is intentionally retained. The next checkpoint needs the user's map-research outcome before selecting its replacement.
