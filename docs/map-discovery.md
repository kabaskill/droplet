# Germany place and station discovery

City search resolves German place names against a local index. The overview and map use readings stored by Droplet’s workers.

## Map and place sources

The approved renderer is MapLibre GL JS, with Protomaps PMTiles containing OpenStreetMap-derived geometry. The verified extract of the **20261029** Protomaps build uses bounding box **5.8,47.2,15.1,55.1**, zooms **0–12**, and is **887,284,596 bytes** (about 846 MiB). The CLI dry run estimated 931 MB transferred; the extracted archive passed `pmtiles verify`. The bounding box includes border context; it is not a polygon-clipped national boundary. Higher interactive zooms overzoom these tiles, so this is not a street/address-search product. Outside the extract some map areas are blank. Source geometry supplies city, river and lake detail, not measurement coverage or water-body assessments.

The file stays in ignored `.local-data/checkpoint-5/germany.pmtiles`. FastAPI serves HTTP range requests at `/api/discovery/basemap.pmtiles`; the browser's PMTiles protocol reads only needed ranges. Set `GERMANY_PMTILES_PATH` to override the local path. The MVP needs no hosted tile account or key. Fonts and sprites still come from Protomaps' public GitHub assets; it is **not a fully offline basemap**. Missing map content leaves search and the station list usable. Do not hotlink the Protomaps planet build as an application tile backend.

Sources: [Protomaps downloads](https://docs.protomaps.com/basemaps/downloads), [PMTiles CLI](https://docs.protomaps.com/pmtiles/cli), [MapLibre integration](https://docs.protomaps.com/basemaps/maplibre), [OSM attribution](https://www.openstreetmap.org/copyright). OSM/Protomaps attribution remains visible on the map. The MapLibre worker is explicitly bundled by Vite so both development and production resolve its assets.

The local place index uses **BKG GN250** official locality names and **VG250** generalized municipality boundaries. The imported release contains **45,858 localities**, including villages, neighbourhoods and aliases, and **10,949 municipality geometries** after unioning multipart records by AGS. This is the GN250 selection at 1:250,000 scale, not a guarantee that every hamlet/address is catalogued. GN250 points are locations within the named object, not surveyed city centres. Municipality boundaries are not village/neighbourhood boundaries; the interface says so. No boundary is invented when the AGS join is absent.

- [GN250 CSV archive](https://daten.gdz.bkg.bund.de/produkte/sonstige/gn250/aktuell/gn250.utm32s.csv.zip), [GN250 documentation](https://sgx.geodatenzentrum.de/public/gdz/dokumentation/deu/gn250.pdf).
- [VG250 WFS](https://sgx.geodatenzentrum.de/wfs_vg250?service=WFS&request=GetCapabilities), [VG250 product](https://gdz.bkg.bund.de/index.php/default/wfs-verwaltungsgebiete-1-250-000-stand-01-01-wfs-vg250.html).
- Credit **© BKG 2026**, [Datenlizenz Deutschland – Namensnennung 2.0](https://www.govdata.de/dl-de/by-2-0), with [GN250 contributing sources](https://sgx.geodatenzentrum.de/web_public/gdz/datenquellen/datenquellen_gn250.pdf).

GN250 EPSG:25832 coordinates are transformed in PostGIS to EPSG:4326; MapLibre renders them in Web Mercator. Stable application identifiers are `bkg:<NNID>`, source municipality identifiers retain leading zeroes, and station identifiers remain provider-qualified. Map tile feature IDs are not used to join environmental evidence. Search uses normalized local text, pg_trgm fuzzy matching and a prefix preference, displaying municipality/district/state to distinguish duplicate names. It sends no geocoder requests.

## Matching and observations

The city overview requests `/api/discovery/locations/{place_id}?topic=all`. For each of the five topics, matching starts within 50 km and expands to 100 km and then 150 km when fewer than three stations have current readings. Each topic returns up to 30 candidates. The first ranked station with a stored reading supplies the overview value. The response includes its identity, distance, observation time and whether it lies inside the municipality.

Current readings rank first. Water topics also consider whether the same river name appears within the municipality. Air matching considers municipality inclusion, proximity and background-station status. The city view preserves the selected station’s own measurement and gauge reference. Numbered map clusters count stations.

Search requires at least two characters. Press Enter to choose the first match for the current text. The five overview rows open concise reading details. History, time ranges and known gaps are on the Trends page. Other stations expand in the page without a separate scroll area. Select a map marker to inspect an individual station.

City requests share a public Redis snapshot per place and topic. PostgreSQL supplies the observations and a transactional cache generation. A station catalogue import invalidates city snapshots nationally. A committed observation insert, correction or withdrawal invalidates snapshots within the 150 km station search radius. Entries expire after at most ten minutes, or earlier when a candidate could change freshness and affect ranking. Each response recomputes reading ages and includes the latest incremental check for each provider. `meta.cache` reports `hit`, `miss` or `bypass` (Redis unavailable).

Workers check providers independently. River level and flow stay current for two hours, air quality for three hours and weather for 36 hours, measured from observation time. The city overview polls every minute. Manual Refresh compares the displayed city readings with the latest snapshot and reports changed topics, station measurement times and provider check status.

## Reproduce locally

Use Python 3.12 with `backend/requirements.txt`, PostgreSQL 16/PostGIS 3.5 and Redis from `compose.yml`. **For an existing pre-checkpoint-5 database, back up and restore into the new volume first**; see recovery below. Run `alembic upgrade head` to create the additive discovery schema and its pg_trgm and PostGIS extensions. SQLite supports existing unit tests, not geographic discovery.

```sh
# From repository root, using your Python environment:
python -m backend.services.discovery_download .local-data/checkpoint-5
python -m backend.services.place_import .local-data/checkpoint-5
python -m backend.cli sync --source all
```

The download command uses the official current releases, bounded download sizes and atomic file replacement. Import validates national counts/coordinates, transforms/repairs geometry, hashes the CSV and canonical boundary features (excluding the per-request WFS timestamp), retains raw file hashes for provenance, and promotes in one transaction. Future source releases will have different hashes/counts; review changed releases before promoting them. The verified combined release hash is `4226a07d965e63666fb0b54e9badd80fdbbfaaa33f09d4acefd9c88b89060f90`.

Install the official [go-pmtiles CLI release](https://github.com/protomaps/go-pmtiles/releases) (verified version 1.31.2). Select an available dated build; the build archive has finite retention. Estimate before downloading:

```sh
pmtiles extract https://build.protomaps.com/20261029.pmtiles .local-data/checkpoint-5/germany.pmtiles --bbox=5.8,47.2,15.1,55.1 --maxzoom=12 --dry-run
pmtiles extract https://build.protomaps.com/20261029.pmtiles .local-data/checkpoint-5/germany.pmtiles --bbox=5.8,47.2,15.1,55.1 --maxzoom=12 --download-threads=2
pmtiles verify .local-data/checkpoint-5/germany.pmtiles
```

A missing PMTiles archive returns HTTP 503 for map content. City search and measurement details remain available. The archive size above excludes observations, indexes and database backups.

The local launcher starts the API, frontend, worker and scheduler together. See [local development](local-development.md) for commands, ports and sync schedules.

## Upgrade and recovery

Prepare an existing PostgreSQL database for PostGIS with a backup and a restore into a separate volume. See the [migration and rollback runbook](../deploy/jarvis/README.md) for the procedure.

The local rehearsal preserved `.local-backups/checkpoint-5/before.dump`, restored it into the new PostGIS database, and later created `final.dump` and the finalized `verified.dump`. Separate databases `droplet_checkpoint5_before_restore`, `droplet_checkpoint5_snapshot_restore` and `droplet_checkpoint5_verified_restore` verified recovery without overwriting the app database. All 882 original evidence rows and the original saved/default place were retained. An isolated snapshot held 1,733 evidence rows, 45,858 localities, 10,949 boundaries and 2,320 stations. The finalized `verified.dump` restore contained 2,578 evidence rows with the same locality/boundary/station and saved-place counts. Subsequent source imports can increase evidence counts.

Discovery tables are independent and additive; checkpoint-4 migration markers are unchanged. Rolling back application code to checkpoint 4 can keep the new PostGIS volume and additive tables/evidence. City saves remain stored but the older UI cannot resolve them; forward migration restores the feature. Returning to the original volume restores only the pre-upgrade snapshot and omits later writes, so preserve a current backup first. No destructive schema rollback is required.

Run the repeatable integration checks against an explicitly supplied restored clone URL ending in `_restore`:

```sh
CHECKPOINT_RESTORE_DATABASE_URL='<private clone URL>' python -m backend.tests.verify_discovery_postgres
```

The script verifies idempotency, fuzzy/duplicate search, spatial inclusion/indexes and real saved-city/default routes with isolated test identities. All test saves roll back. It requires the matching local BKG inputs for import-idempotency verification. Do not point it at the app database.
