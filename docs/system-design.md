# System design

The read path and import path are separate. A slow provider does not delay a request for data already stored in Droplet.

## Reading a city

```mermaid
sequenceDiagram
    participant Browser
    participant API
    participant Redis
    participant Database
    Browser->>API: Load selected place and topics
    API->>Database: Read place and cache generation
    API->>Redis: Look up city snapshot
    alt Snapshot matches generation and expiry
        Redis-->>API: Cached stations and selection
    else Missing, expired or unavailable cache
        API->>Database: Read nearby stations and observations
        API->>API: Rank stations for each topic
        API->>Redis: Store snapshot if available
    end
    API->>API: Update reading ages
    API->>Database: Read provider check status
    API-->>Browser: Readings, stations, boundary and status
```

The browser refreshes the city overview every minute. Manual Refresh reloads stored data and reports changed readings and provider-check times. It does not start a provider import.

Trends and assessments read PostgreSQL directly. Assessments return observation IDs and revision numbers so their inputs can be traced.

## Importing observations

```mermaid
flowchart TD
    Trigger[Schedule or CLI] --> Lock{Source lock available?}
    Lock -->|No| Skip[Return already_running]
    Lock -->|Yes| Catalog[Load station catalogue]
    Catalog --> Plan[Plan source and station windows]
    Plan --> Fetch[Download bounded batches]
    Fetch --> Validate[Parse and validate]
    Validate --> Transaction[Store observations and window status]
    Transaction --> Revise[Archive changed observations]
    Revise --> Generation[Advance affected cache generation]
    Generation --> Result[Record source run result]
```

A PostgreSQL advisory lock prevents two imports of the same source from running together. Different sources can run independently. Observation writes and successful window checkpoints commit together. A failed station window is recorded separately and does not undo other completed windows.

Incremental imports overlap previous data to collect corrections and recover gaps. Backfills record their requested windows and resume completed work. Bounds outside an adapter's supported history are recorded as unavailable, not filled with invented values.

## Cache consistency

City snapshots include API/view/interpretation versions, place release, topic and database generation. Catalogue updates invalidate them broadly. Observation changes increment a station generation; the city cache includes nearby station generations within 150 km.

Snapshots expire after at most ten minutes, or sooner at a freshness transition. Reading age is based on observation time, never cache-build time. Corrupt or unavailable Redis entries fall back to database reads. Saved places are read by subject and are not shared through the public snapshot cache.

## Failure behavior

- **Provider failure:** keep existing observations; record failed or partial work. Readings can become stale.
- **Redis failure:** public city reads bypass the cache. Background jobs still need a working broker to receive tasks.
- **Database failure:** the API returns a temporary-unavailable error; it does not fabricate readings.
- **Missing map archive:** the basemap endpoint returns 503. Search and measurements can still work.
- **Keycloak failure:** public browsing remains independent; sign-in and private operations may fail.
- **Missing history or changed station metadata:** show gaps or omit unsupported comparisons.

See [API limits](api.md), [evidence rules](environmental-evidence-contract.md) and [local operations](local-development.md).
