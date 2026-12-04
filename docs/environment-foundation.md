# Data model

The current API reads a normalized observation store. Geography and saved places are separate from provider measurements.

```mermaid
erDiagram
    data_sources ||--o{ monitoring_stations : supplies
    monitoring_stations ||--o{ station_metrics : supports
    metrics ||--o{ station_metrics : defines
    station_metrics ||--o{ observations : contains
    observations ||--o{ observation_revisions : archives
    monitoring_stations ||--o{ synchronization_windows : tracks
    data_sources ||--o{ source_runs : records

    observations {
        bigint id PK
        text station_id FK
        text metric_id FK
        timestamptz start_at
        timestamptz end_at
        text resolution
        float value
        text quality
        integer revision
        jsonb metadata
        text content_hash
    }
    saved_places {
        text user_subject PK
        text region_id PK
        boolean is_default
    }
    discovery_locations {
        text id PK
        text ags
        geometry geom
        text release_id
    }
    discovery_areas {
        text id PK
        geometry geom
    }
    discovery_stations {
        text id PK
        geometry geom
        bigint observation_generation
    }
```

## Observation identity

A logical observation is unique by station, metric, resolution, start and end. The row holds the current value. A changed row is archived by a PostgreSQL trigger in `observation_revisions`; its revision number increases. Identical content is not rewritten. A provisional import cannot replace checked data unless its source-quality flags allow that replacement.

`station_metrics` identifies which dataset supplies a station's metric. Units and aggregation meanings come from `metrics`; source attribution comes from `data_sources`. Metadata preserves details such as gauge datum or historical station location. See [evidence rules](environmental-evidence-contract.md).

## Geography

- `discovery_locations`: searchable BKG names and points; IDs use `bkg:<NNID>`.
- `discovery_areas`: municipality geometry, joined by the place's AGS code when available.
- `discovery_stations`: the active geographic projection used by discovery and cache invalidation.
- `monitoring_stations`: provider station catalogue for observations, including inactive stations with history.

The two station tables use the same provider-qualified ID but serve different read paths. A place has nearby candidates selected at request time; there is no assertion that one station measures the whole place.

## User data

`saved_places` uses the composite key `(user_subject, region_id)`. The API keeps the historical field name `regionId` for city IDs. Updates are serialized per subject in PostgreSQL so setting a default clears that user's previous default. Better Auth stores hashed credentials and sessions in the application PostgreSQL database; place choices remain subject-scoped.

## Schema compatibility

Alembic revisions create the baseline, import the normalized store, add explicit backfill tracking and add station cache generations. Older typed evidence and water/weather tables remain for migration compatibility. New public observation queries and scheduled imports use `backend/platform`, not the old read models.

The architecture transition is deployed. See [architecture history and compatibility](architecture-assessment.md) before changing or removing legacy tables.
