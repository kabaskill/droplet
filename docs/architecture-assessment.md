# Droplet migration assessment

The measured-water release recovered in commit `8818801a` is the deployed baseline. Local `main` adds localization, a revision-aware evidence store, temperature and discharge, and PostGIS place discovery. The working tree already retires the climate/AI dashboard and adds city-first navigation, saved cities, and UBA air quality. The baseline backend suite passed 63 tests before migration work began.

| Retain | Migrate or add |
| --- | --- |
| React routing, map and PMTiles, locale support, the city/station distinction and station-level readings | Move historical queries and source details to generated contracts for the public API |
| Keycloak realm and existing saved-place subject and region identifiers | Move Flask routes to ASGI with the existing city, tile, and account response contracts |
| Valid gauge, rainfall, temperature, discharge and air records, with evidence and station configuration | Import history into a normalized schema through additive Alembic revisions |
| PostGIS place and boundary catalogues, Celery/Redis and existing source parsers where compatible | Add station and metric discovery, bounded HTTPX adapters, durable checkpoints, and scheduled synchronization |
| Current local PostGIS 16 setup and the verified local backup | Rehearse both an empty install and migration from the measured-data backup. Jarvis currently uses plain PostgreSQL 16 Alpine and needs a same-major PostGIS-compatible replacement |

Startup currently creates schema, the read models are coupled to typed evidence tables, and weather acquisition depends on discovery traffic. Redis serves as both a cache and a broker. Public historical queries need a database-only path with clear coverage and freshness. Old retention, checkpoint stops, proposed professional tiers and climate-index calculations are superseded. A 24-hour rainfall total must remain distinct from an hourly increment, gauge datums must remain traceable, and nearby readings must remain attributable to individual stations.

Implementation order is additive schema and import, provider adapters and synchronization, FastAPI compatibility and public API, frontend contracts, then local restore rehearsal and operational verification.
