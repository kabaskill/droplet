# Scheduled ingestion

Systemd user timers start one short-lived Podman container per source. There is no resident Python ingestion process and no task broker. The service runs `python -m backend.cli sync --source <source>`, exits and removes its container. Redis is only an optional read cache.

| Source | Default schedule, Europe/Berlin | Data |
| --- | --- | --- |
| PEGELONLINE | :00, :15, :30, :45 each hour | River levels and flow |
| UBA | :05, :20, :35, :50 each hour | Air quality |
| DWD | 11:30 and 15:30 | Hourly temperature and precipitation archives |

Timers add up to 30 seconds of jitter. `Persistent=true` catches up after downtime; it does not enqueue a separate job for every missed tick. A source's systemd service cannot overlap itself, and a PostgreSQL session advisory lock also prevents overlap with manual runs or backfills. Different sources may run concurrently.

## Incremental and historical work

A regular sync loads only aggregated failed incremental windows and compact checkpoints. It does not load completed historical backfill rows into Python. Successful empty/unavailable checks advance the checked-through position, while overlapping recent windows still collect late publications and corrections. Failed windows do not advance that position.

UBA requests share calendar-day bounds across stations. Recent fetches run newest-first so current readings are not delayed behind older catch-up windows. PEGELONLINE sync bounds retain minute precision; weather and air use completed-hour bounds.

Backfills are explicit CLI operations. PostgreSQL merges adjacent completed backfill ranges before returning them to Python, so resuming a national import does not materialize millions of per-window records in the job. Observation writes and window status commit together; repeat writes are idempotent and preserve revisions. An interrupted run is recorded as interrupted when the next run acquires its source lock.

## Limits and failure handling

Regular job containers have a 768 MiB memory limit and one CPU; `/tmp` is a bounded 128 MiB tmpfs. The service times out after six hours and retries failures after ten minutes. A failed or partial CLI run exits nonzero. Provider-specific HTTP retries remain bounded; rate limiting stops further work in that run. Existing readings remain available and visibly age if upstream data is missing.

The memory limit is a ceiling, not a reservation. The systemd service itself runs Podman; container memory is charged to its delegated container cgroup. Use `podman stats` during a job rather than treating the service's `MemoryPeak` as the Python process peak. Between jobs there is no ingestion container.

## Freshness

A browser refresh reloads stored observations and never starts an import. A successful job does not guarantee a newer observation: the provider may publish late or omit a station. The DWD `recent` archives used here can end at the previous day's final hour. Polling those same files every 15 minutes would not create newer weather observations; a more timely weather product is separate work.

Weather checks run after the observed morning publication window, with an afternoon check for delayed files. On 4 December 2026, Darmstadt's temperature and rain archives were updated at 09:40 and 10:05 Berlin time with observations through the previous day's 23:00 UTC. The former 03:45 check preceded publication and left the new files waiting until the afternoon; the morning check was moved to 11:30. Publication times can vary, so source timestamps and stale warnings remain authoritative.

Current UI freshness thresholds are two hours for river data, three hours for air and 36 hours for weather. All readings retain their actual measurement time. These thresholds describe product eligibility, not the last successful job time.

See [operations](../deploy/jarvis/operations.md) for timer status, run history, logs and manual invocation, and [system design](system-design.md) for transactional writes and cache invalidation.
