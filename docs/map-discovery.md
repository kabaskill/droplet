# Germany place and station discovery

Implemented locally in checkpoint 5, 30 October 2026. No deployment is implied.

## Map and place sources

The approved renderer is MapLibre GL JS, with Protomaps PMTiles containing OpenStreetMap-derived geometry. The verified extract of the **20261029** Protomaps build uses bounding box **5.8,47.2,15.1,55.1**, zooms **0–12**, and is **887,284,596 bytes** (about 846 MiB). The CLI dry run estimated 931 MB transferred; the extracted archive passed `pmtiles verify`. The bounding box includes border context; it is not a polygon-clipped national boundary. Higher interactive zooms overzoom these tiles, so this is not a street/address-search product. Outside the extract some map areas are blank. Source geometry supplies city, river and lake detail, not measurement coverage or water-body assessments.

The file stays in ignored `.local-data/checkpoint-5/germany.pmtiles`. Flask serves conditional HTTP Range requests at `/api/discovery/basemap.pmtiles`; the browser's PMTiles protocol reads only needed ranges. Set `GERMANY_PMTILES_PATH` to override the local path. The MVP needs no hosted tile account or key. Fonts and sprites still come from Protomaps' public GitHub assets; it is **not a fully offline basemap**. Missing map content leaves search and the station list usable. Do not hotlink the Protomaps planet build as an application tile backend.

Sources: [Protomaps downloads](https://docs.protomaps.com/basemaps/downloads), [PMTiles CLI](https://docs.protomaps.com/pmtiles/cli), [MapLibre integration](https://docs.protomaps.com/basemaps/maplibre), [OSM attribution](https://www.openstreetmap.org/copyright). OSM/Protomaps attribution remains visible on the map. The MapLibre worker is explicitly bundled by Vite so both development and production resolve its assets.

The local place index uses **BKG GN250** official locality names and **VG250** generalized municipality boundaries. The imported release contains **45,858 localities**, including villages, neighbourhoods and aliases, and **10,949 municipality geometries** after unioning multipart records by AGS. This is the GN250 selection at 1:250,000 scale, not a guarantee that every hamlet/address is catalogued. GN250 points are locations within the named object, not surveyed city centres. Municipality boundaries are not village/neighbourhood boundaries; the interface says so. No boundary is invented when the AGS join is absent.

- [GN250 CSV archive](https://daten.gdz.bkg.bund.de/produkte/sonstige/gn250/aktuell/gn250.utm32s.csv.zip), [GN250 documentation](https://sgx.geodatenzentrum.de/public/gdz/dokumentation/deu/gn250.pdf).
- [VG250 WFS](https://sgx.geodatenzentrum.de/wfs_vg250?service=WFS&request=GetCapabilities), [VG250 product](https://gdz.bkg.bund.de/index.php/default/wfs-verwaltungsgebiete-1-250-000-stand-01-01-wfs-vg250.html).
- Credit **© BKG 2026**, [Datenlizenz Deutschland – Namensnennung 2.0](https://www.govdata.de/dl-de/by-2-0), with [GN250 contributing sources](https://sgx.geodatenzentrum.de/web_public/gdz/datenquellen/datenquellen_gn250.pdf).

GN250 EPSG:25832 coordinates are transformed in PostGIS to EPSG:4326; MapLibre renders them in Web Mercator. Stable application identifiers are `bkg:<NNID>`, source municipality identifiers retain leading zeroes, and station identifiers remain provider-qualified. Map tile feature IDs are not used to join environmental evidence. Search uses normalized local text, pg_trgm fuzzy matching and a prefix preference, displaying municipality/district/state to distinguish duplicate names. It sends no geocoder requests.

## Matching and observations

`nearby/1` searches with geodesic distance, initially 50 km, expanding to 100 and then 150 km when fewer than three current stations support the selected topic. It returns up to 30 stations, sorted deterministically by current/stale/missing readings, a cautious same-named-river hint for water topics, municipality inclusion, distance and stable ID. It highlights the first current candidate; users can select another. All results have `representative: false`. Even a same-name river hint does not prove hydrological connectivity. Neither spatial inclusion nor the nearest gauge establishes conditions throughout a city. No gauge values are averaged or combined.

Only one layer is active: gauge level, discharge, complete 24-hour rainfall, or hourly air temperature at 2 m. Numbered clusters count stations, not averaged measurements. Individual markers and list entries expose station identity, topic, timestamps and availability; popovers add source/provisional status and rainfall window. The municipality outline is context only. No-current/absent-source cases remain explicit. PEGELONLINE covers federal waterways, not every municipal river; Munich is a useful example where nearby available gauges are on other waterways.

The first catalogue imported 617 gauges with valid W readings and 1,703 DWD station entries. Rejected/invalid source readings are not substituted. The worker preserves original evidence and revisions in the existing typed tables. National DWD metadata does not imply all readings have been imported: city requests queue at most three nearest stations per weather topic within 150 km, and manually selected weather stations can queue their own acquisition. Each station has a six-hour request/attempt gate. DWD failures retain prior observations; the UI continues to label stale/missing readings. Catalogue tasks refresh every 30 minutes through the existing Celery scheduler. DWD observation acquisition is demand-driven, not a download of every station every cycle.

The existing 2-hour gauge/discharge and 36-hour weather freshness thresholds apply on every response, including cache hits. Weather is provisional source publication, not necessarily live weather. Geometry/search use the metadata cache generation; measurement views use measurement generations. Redis is optional for reading cached views. Queue failure does not fail place discovery. Import promotion is transactional and content-hashed; an unchanged release is a no-op and invalid input cannot replace the prior index. Previously indexed place IDs remain available for saved-place references even when no longer active in search.

## Reproduce locally

Use Python 3.12 with `backend/requirements.txt`, PostgreSQL 16/PostGIS 3.5 and Redis from `compose.local.yml`. **For an existing pre-checkpoint-5 database, back up and restore into the new volume first**; see recovery below. API startup creates the additive discovery schema and pg_trgm/PostGIS extensions. SQLite supports existing unit tests, not geographic discovery.

```sh
# From repository root, using your Python environment:
python -m backend.services.discovery_download .local-data/checkpoint-5
python -m backend.services.place_import .local-data/checkpoint-5
python -c 'from dotenv import load_dotenv; load_dotenv(".env.local"); from backend.services.discovery_ingestion import refresh_catalog; print(refresh_catalog())'
```

The download command uses the official current releases, bounded download sizes and atomic file replacement. Import validates national counts/coordinates, transforms/repairs geometry, hashes the CSV and canonical boundary features (excluding the per-request WFS timestamp), retains raw file hashes for provenance, and promotes in one transaction. Future source releases will have different hashes/counts; review changed releases before promoting them. The verified combined release hash is `4226a07d965e63666fb0b54e9badd80fdbbfaaa33f09d4acefd9c88b89060f90`.

Install the official [go-pmtiles CLI release](https://github.com/protomaps/go-pmtiles/releases) (verified version 1.31.2). Select an available dated build; the build archive has finite retention. Estimate before downloading:

```sh
pmtiles extract https://build.protomaps.com/20261029.pmtiles .local-data/checkpoint-5/germany.pmtiles --bbox=5.8,47.2,15.1,55.1 --maxzoom=12 --dry-run
pmtiles extract https://build.protomaps.com/20261029.pmtiles .local-data/checkpoint-5/germany.pmtiles --bbox=5.8,47.2,15.1,55.1 --maxzoom=12 --download-threads=2
pmtiles verify .local-data/checkpoint-5/germany.pmtiles
```

No PMTiles download blocks API/search startup. A missing archive returns a clear 503 for map content. Keep approximately 1.2 GB free for the archive, source files and index, plus extra space for downloads, container images and database backups. The verified app database was about 85 MB; database growth depends on retained evidence. Do not commit downloaded archives, private configuration or backups.

Install frontend dependencies with `cd frontend && bun install --frozen-lockfile`. `bun.lock` is the lockfile; there is no npm lockfile. Start API/Vite using [local development](local-development.md), and a worker and scheduler from the repository root:

```sh
python -c 'from dotenv import load_dotenv; load_dotenv(".env.local"); from backend.workers.celery_app import celery_app; celery_app.worker_main(["worker","--loglevel=info","--concurrency=2"])'
python -c 'from dotenv import load_dotenv; load_dotenv(".env.local"); from backend.workers.celery_app import celery_app; celery_app.start(["beat","--loglevel=info","--schedule=/tmp/droplet-celerybeat"])'
```

## Upgrade and recovery

Checkpoint 5 switches the local PostgreSQL image to `postgis/postgis:16-3.5-alpine` and a **new** `postgres_geo_data` volume. The old `postgres_data` volume remains declared and untouched. Do not simply switch the image and assume the new empty volume contains the old database. Stop writers; use the private `pg_dump -Fc` backup workflow in [local operations](local-development.md), start only the new database container, and restore the dump with `pg_restore` before starting the API. Redis and Keycloak volumes remain unchanged.

The local rehearsal preserved `.local-backups/checkpoint-5/before.dump`, restored it into the new PostGIS database, and later created `final.dump` and the finalized `verified.dump`. Separate databases `droplet_checkpoint5_before_restore`, `droplet_checkpoint5_snapshot_restore` and `droplet_checkpoint5_verified_restore` verified recovery without overwriting the app database. All 882 original evidence rows and the original saved/default place were retained. An isolated snapshot held 1,733 evidence rows, 45,858 localities, 10,949 boundaries and 2,320 stations. The finalized `verified.dump` restore contained 2,578 evidence rows with the same locality/boundary/station and saved-place counts. Subsequent source imports can increase evidence counts.

Discovery tables are independent and additive; checkpoint-4 migration markers are unchanged. Rolling back application code to checkpoint 4 can keep the new PostGIS volume and additive tables/evidence. City saves remain stored but the older UI cannot resolve them; forward migration restores the feature. Returning to the original volume restores only the pre-upgrade snapshot and omits later writes, so preserve a current backup first. No destructive schema rollback is required.

Run the repeatable integration checks against an explicitly supplied restored clone URL ending in `_restore`:

```sh
CHECKPOINT_RESTORE_DATABASE_URL='<private clone URL>' python -m backend.tests.verify_discovery_postgres
```

The script verifies idempotency, fuzzy/duplicate search, spatial inclusion/indexes and real saved-city/default routes with isolated test identities. All test saves roll back. It requires the matching local BKG inputs for import-idempotency verification. Do not point it at the app database.
