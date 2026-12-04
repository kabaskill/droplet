# Changelog

## 4 December 2026 — adaptive public city cache

- Warm 20 municipalities from Germany's population ranking, adapting to seven days of anonymous city selections.
- Share city snapshots across topics; coordinate rebuilds with expiring Redis leases and refresh ahead of expiry.
- Invalidate on nearby observation/catalogue changes while preserving caches after unchanged imports. Validate map badge generations too.
- Run warming in short-lived systemd jobs; retain PostgreSQL fallback and bounded Redis memory.


## Weather schedule correction — 4 December 2026

- Moved DWD archive checks from 03:45/15:45 to 11:30/15:30 Europe/Berlin. The early-morning check ran before the daily weather files were published, leaving newer observations uncollected until the afternoon.
- Kept the twice-daily job count and existing resource limits. Weather timestamps still reflect the daily source product rather than implying real-time measurements.

## Main release — 4 December 2026

- Preserved pre-merge `main` (`c8fa75fe`) on `legacy`, including the previous worker and identity implementation. Merged the optimized runtime into `main`.
- Promoted the canonical Jarvis checkout at `~/projects/droplet`, with `:main` application images and matching service/timer definitions.
- Retired the five temporary trial containers, their autostart definitions and the test SSH tunnel after public-site verification. Existing production data, auth settings and source schedules were retained.

## optimized-v2 — 4 December 2026 (awaiting merge)

- Deployed Better Auth and the optimized frontend/API on Jarvis after public HTTPS account and administrator integration checks. Removed the retired identity service, configuration, volume and old runtime images.
- Replaced persistent Celery worker/Beat services with enabled systemd timers and disposable CLI containers. River/air imports run every 15 minutes; DWD archive checks remain twice daily. Redis is now only a bounded, non-persistent read cache.
- Stopped loading historical backfill rows into regular syncs; compacted backfill recovery ranges in PostgreSQL, advanced empty checked-through windows, shared UBA day requests and prioritized newest data. River syncs retain minute precision.
- Added regression checks for recovery/checkpoint behavior and verified real source imports on Jarvis. Updated runtime, account, deployment, testing and operations documentation.
- Retained the isolated test environment; public email delivery and monitoring remain deferred.

## 0.2.0 — 29 November 2026

### Deployment

- Merged `droplet-v2` into `main` and deployed to Jarvis with Podman, using the existing Caddy and Cloudflare routes.
- Started a fresh PostgreSQL/PostGIS database and Redis store. Old measurements and saved places were not imported; Keycloak accounts were preserved. No database backup was created for this reset.
- Imported 45,858 German places, installed the Germany map archive and removed the local development containers.
- Launched email/password sign-in without Google or GitHub options.

### 30 November 2026

- Confirmed successful initial PEGELONLINE, DWD and UBA backfills. Weather and air imports requested one year; PEGELONLINE supplied its available recent window. Provider gaps remain explicit.
- Fixed the backfill cleanup command so an already-removed container does not trigger a failed service and redundant retries. Stopped the redundant runs and disabled all three initial backfill services; regular source synchronization continues.
- Updated documentation to describe the completed deployment, current operations and retained schema compatibility code.

### Application changes

- Use FastAPI and a normalized station observation store, with resumable source imports and retained migration compatibility.
- Add a dedicated Trends route, condition assessments, map station previews and measurement filters.
- Share measurement colours across maps, readings and charts; brighten dark mode and simplify sidebar content.
- Consolidate environment configuration, remove retired ingestion jobs and update application documentation.

## Development history

The entries below record earlier implementations and verification checkpoints. They do not describe the current deployment status.

### City measurements and local verification · November 2026

- City searches show five station-attributed readings together. Enter selects the first match for the current query. Each reading opens a full-width detail view with history, source information and coverage gaps.
- The map, sidebar, charts and form controls follow the active theme. The button beside the language selector and the D shortcut share the same preference.
- FastAPI serves city and station data from PostgreSQL/PostGIS. Celery workers ingest PEGELONLINE, DWD and UBA on independent schedules and resume from stored checkpoints. The frontend uses Vite+ and a generated client for the public API.
- On November 22, the restarted local scheduler dispatched all three overdue syncs. All succeeded and advanced stored timestamps. The one-year national backfill requests also succeeded. PEGELONLINE supplied its available 31-day interval. Station chart samples for Darmstadt, Hamburg and Munich matched the database.
- Fixed UBA’s fixed-CET end-of-day timestamp (`24:00:00`). Reprocessing the local year recovered 487,543 midnight pollutant readings. Darmstadt’s May 24 nitrogen-dioxide series now has all 24 hours, including the final value of 10 µg/m³. On November 17 the nationwide midnight response supplied none of the four tracked pollutants, so that gap remains.

### Earlier local checkpoints

- Replaced `water.css` with Tailwind utilities. Bounded city/state details to the viewport with independent scrolling and overscroll containment, including the mobile map/details layout.

- Completed local checkpoint 5: MapLibre with an 887 MB local Germany PMTiles extract, BKG search across 45,858 localities, PostGIS municipality boundaries and deterministic nearby station selection. Added individual gauge/discharge/rainfall/temperature layers, bilingual station details, mobile/list alternatives, manual station acquisition and saved/default city support. Nearby gauges do not represent whole-city water conditions.
- Preserved the original PostgreSQL volume while restoring existing evidence/accounts into a new PostGIS volume. Verified 99 backend tests, 8 localization tests, lint/types/build, production map worker/tiles, EN/DE desktop/mobile flows, real source imports and isolated PostgreSQL restore/account-isolation checks. Documented sources, attribution, storage, preparation, cache rules and recovery. Stopped before checkpoint 6a; no push or deployment.

- Completed local checkpoint 4: expanded verified same-river gauge choices, independent discharge readings, published reference periods, and provisional DWD hourly temperature at 2 m alongside complete rainfall windows. Added a compact English/German overview and deliberately opened topic details, source context and charts.
- Added migration 004, evidence-preserving checkpoint-3 rollback, topic-specific cache invalidation and recorded-source regression fixtures. Verified 88 backend tests, 8 localization tests, frontend lint/types/build, live source ingestion, cached views, desktop/mobile EN/DE journeys and PostgreSQL upgrade/restore/rollback. Stopped before checkpoint 5; the existing map remains and no push or deployment occurred.

- Completed local checkpoint 3: additive typed evidence/revisions and place associations, provenance and release promotion, independent bounded gauge/rainfall jobs, source-check diagnostics, versioned Redis caches with age-correct responses and private scope isolation. Existing accounts, saved/default places and measured history remain compatible.
- Verified 72 backend tests, 8 localization tests, frontend lint/types/build, PostgreSQL restore/rollback and concurrent writers, live Redis outage recovery, independent source refresh and EN/DE signed-in history. Added policy and recovery documentation. Future source tables are empty extension points; no new source integration, map selection, push or deployment is included.

- Completed local checkpoint 2: English/German catalogues, persisted language choice, browser/default fallback, locale-aware measurements/dates/relative times/plurals, and translated active navigation, maps, history, account/error screens and accessible labels. Timezone and canonical API evidence remain independent of language.
- Added stable water API validation codes, Keycloak locale handoff and bilingual fresh-realm configuration. Verified 44 backend tests, 8 localization tests, frontend lint/types/build, desktop/mobile layouts, local sign-in/out and saved/default places. Added isolated Podman startup/stop/recovery documentation and verified persistent local volumes; no source expansion, schema migration or deployment is included.
- Completed the local checkpoint-1 proposal for review: English/German desktop/mobile overview, topic detail and professional exploration, a three-free-tier capability matrix preserving existing signed-in history, and typed evidence/place/finding contracts with traceable example cases.
- Added bounded source selections, open decision records and baseline verification evidence (42 backend tests, frontend type checking/lint, local Podman/Compose configuration). Running-stack verification was pending at checkpoint 1 and completed at checkpoint 2. Checkpoint 1's deliverables are documentary; no interface, schema, ingestion or deployment was included in that checkpoint.
- Added a draft implementation plan for the environmental-data overhaul, with eight local checkpoints, per-source commit stops, early English/German localization, and Podman-based verification.
- Replaced the older water-focused roadmap; retained source research and historical release notes as reference material.
- Recorded that the map source remains undecided and that Jarvis work is excluded from the local implementation plan. These entries describe planning changes, not implemented product features.
- Reconciled the measured-water implementation with the verified running Jarvis release, preserved it in Git, and updated the plan's preflight to use the recovered `main` baseline instead of treating deployed source as unexplained local work.

## 2026-10-17

- Released the measured-water experience with verified gauge identities, raw water levels, source reference comparisons, recent changes, and complete observed rainfall windows.
- Added measured observation storage and migrations, verified historical backfill, public recent history, authenticated extended history, and saved/default places.
- Retired the production index, synthetic/demo, AI, and broader climate routes while preserving existing account identity.
- Restored the Droplet icon and shadcn sidebar, mobile navigation, place selection in URLs, and map pan/zoom, keyboard controls, and session viewport state.
- Updated the Podman deployment definitions and measured-water release notes. The deployed source and running frontend/backend were verified against the local implementation on 28 October 2026 before recording this release in Git.

## 2026-06-10

- Continued selected-region climate refresh and source hardening:
  - Made selected-region climate reads non-blocking by returning cached or pending context immediately and queueing Celery refreshes.
  - Added Redis refresh locks and last-error metadata for selected-region climate refreshes.
  - Changed scheduled all-region climate refresh to enqueue per-region refresh tasks instead of running one long sequential refresh.
  - Skipped future Open-Meteo solar archive rows so current daylight readings are not replaced by end-of-day zero rows.
  - Fetched UBA pollutant measurements concurrently per station to reduce cold climate refresh latency.
  - Displayed climate refresh queued, pending, failed, legacy, and unavailable cache states from backend metadata.
  - Made selected-region climate queries refetch on mount/selection and versioned persisted frontend cache entries with the climate read model.
- Rebuilt Home as a selected-state operations workspace:
  - Replaced the fixed header and icon rail with a collapsible shadcn sidebar for navigation, search, refresh state, and session controls.
  - Added shadcn sidebar, sheet, tooltip, input, separator, skeleton, and mobile detection primitives.
  - Expanded shared UI state for Home layer, selected region, sidebar state, mobile selected-state sheet state, map viewport, and search query.
  - Added a D3-powered Germany state canvas using the checked-in local geometry for pan, zoom, reset, fit, selected-state focus, pointer selection, and keyboard selection.
  - Added Home layers for Overview, Water, Climate, Forecast, and Data quality, with derived state metrics shared by the map and selected-state rail.
  - Replaced legacy Home summary cards and water-system map controls with selected-state filters and layer controls.
  - Reworked the right rail so selected-state metadata, water snapshot, climate context, forecast outlook, warnings, and read-model freshness are peer signals.
  - Replaced the custom mobile selected-state dialog with a responsive shadcn sheet.
  - Removed the legacy Home map wrapper and Panzoom dependency.
  - Updated Home usage documentation for the new workspace workflow.

## 2026-06-09

- Continued selected-region climate read-model hardening:
  - Preserved legacy cache status in stale-while-revalidate metadata instead of collapsing it into stale.
  - Coerced malformed, boolean, or non-finite normalized climate numeric fields to `null` in the stable read model.
  - Surfaced stale, legacy, or bypassed climate source-cache states through sanitized stable warnings.
  - Added stable sunlight warnings for missing shortwave or direct radiation fields.
  - Reduced redundant stable air-quality partial-coverage warnings when specific pollutant gaps are already reported.
  - Kept stable CO2 warnings focused on candidate workflow setup instead of debug-phase notes.

## 2026-06-08

- Added the Phase 3 selected-region climate context read model:
  - Exposed authenticated `GET /api/climate/regions/<region_id>` for all signed-in users.
  - Added per-region Redis stale-while-revalidate caching with a 300 second fresh window and one-hour stale retention.
  - Added scheduled Celery refresh tasks for selected-region climate context caches.
  - Added local configuration examples for the scheduled climate context refresh interval.
  - Made selected-region climate context fresh and stale cache windows configurable.
  - Made the stable climate source timeout configurable through `CLIMATE_SOURCE_TIMEOUT_SECONDS`.
  - Hardened climate timeout config parsing so invalid values fall back to the default.
  - Validated climate region ids before reading or writing selected-region climate cache keys.
  - Versioned selected-region climate context cache keys so read-model shape changes do not reuse older cached payloads.
  - Added stable endpoint cache metadata so callers can distinguish fresh, stale, miss, and bypass responses.
  - Added backend unit coverage for climate cache metadata and air-quality fallback normalization.
  - Returned compact sunlight, air-quality, and CO2 source-status fields for frontend use.
  - Kept raw response summaries, request config, selected debug fields, and debug-stage envelopes out of the stable endpoint.
  - Added compact stable source labels for normalized sunlight and air-quality readings.
  - Preserved `/api/debug/source-normalization` as backend inspection tooling.
- Hardened climate-source normalization and cache behavior:
  - Cached UBA station metadata and per-station pollutant measurements separately to reduce repeated upstream calls.
  - Cached Open-Meteo solar and air-quality fallback payloads for the stable climate flow.
  - Made stable-flow observation and UBA station-index source cache windows configurable.
  - Added stale fallback windows to stable-flow climate source caches so recently expired payloads can remain usable during source refresh.
  - Treated missing clear-sky solar radiation as optional when core irradiance fields are present.
  - Treated zero-radiation solar rows as valid low-sunlight observations instead of partial source failures.
  - Sanitized stable climate warnings so raw upstream timeout strings stay in debug tooling only.
  - Selected UBA air-quality stations by pollutant coverage and observation freshness instead of first usable candidate.
  - Detected stale pollutant-level UBA readings when selected pollutants have mixed observation times.
  - Used Open-Meteo air-quality data to fill missing UBA pollutant readings or as a fallback when UBA has no usable readings.
  - Preserved Open-Meteo fallback freshness and parseability warnings when fallback air-quality data contributes to the selected reading.
  - Kept stable air-quality warnings focused on selected unresolved gaps instead of warnings from skipped station candidates.
  - Normalized stable air-quality station summary fields to predictable strings and preserved UBA station type metadata.
  - Kept skipped UBA station candidate details out of stable air-quality warnings.
- Added frontend climate context support:
  - Added typed climate API models, `fetchRegionClimate`, `useRegionClimate`, and demo fallback data.
  - Rendered selected-state climate context in the Home right rail between region detail and forecast.
  - Added the same climate context to the mobile state detail sheet.
  - Surfaced climate read-model cache freshness in the climate panel header.
  - Displayed fresh-until and stale-until climate cache windows when backend cache metadata provides them.
  - Hardened climate panel timestamp formatting so malformed source timestamps fall back to unavailable labels.
  - Displayed normalized sunlight and air-quality source labels in the climate panel.
  - Included air-quality station type and network in the selected-station summary when available.
  - Aligned the frontend climate query freshness and retention windows with configurable climate cache settings.
  - Showed all normalized air pollutant values in the climate panel.
  - Kept exploratory CO2 source status out of the panel-wide climate availability badge.
  - Added compact overflow counts when climate source sections have more warnings than the panel displays inline.
  - Kept climate loading and error states local to the climate panel so map, snapshots, detail, and forecast remain usable.
  - Presented CO2 as candidate source metadata instead of a live operational score.
- Updated docs for the stable climate endpoint, selected-region frontend behavior, and non-persistent climate data flow.

## 2026-05-30

- Added the Phase 2 climate source normalization plan for backend-only solar, air-quality, and exploratory CO2 source work.
- Added backend climate source contracts and dedicated normalization modules for Open-Meteo solar radiation, UBA air-quality station observations, Open-Meteo air-quality fallback comparison, and CAMS/Copernicus CO2 source candidacy.
- Aligned solar and air-quality fetchers with Open-Meteo satellite archive responses and UBA v4 station/measurement payloads.
- Reused debug-route HTTP state and UBA station metadata across requested regions to avoid repeated source-index downloads.
- Normalized Open-Meteo air-quality fallback data into the same backend air-quality contract used by UBA.
- Tried nearby UBA station candidates when the nearest station has no usable measurements.
- Added debug response metadata and explicit validation for requested source-normalization sections.
- Added normalized climate-source status fields for complete, partial, and unavailable readings.
- Added normalized observation age fields for climate-source debug output.
- Exposed solar direct, diffuse, and direct-normal radiation components in normalized debug output.
- Added units metadata to normalized climate-source debug output.
- Added an optional debug-route region limit for sampling all-region normalization output.
- Marked limited all-region debug responses with selected region ids and sample-only metadata.
- Normalized debug section inputs with case-insensitive parsing, aliases, and duplicate removal.
- Added compact per-section debug summaries with state, status, warning counts, and error counts.
- Added aggregate debug response summaries across selected sections and regions.
- Expanded CO2 debug output with CAMS dataset candidates, region targets, required configuration, and known blockers.
- Added readable solar feasibility labels alongside normalized solar scores.
- Added readable air-risk labels alongside normalized air-quality scores.
- Documented the climate normalization data flow while keeping existing water/weather reservoir snapshot persistence unchanged.

## 2026-05-29

- Expanded the app documentation set and moved the docs index to the root `README.md` so GitHub shows it by default:
  - Added usage, data flow, architecture, and auth documentation links from the root README.
  - Added a transparent snapshot model and calculations document that explains source collection, internal data structures, database storage, frontend read models, formulas, limitations, and future calibration work.
  - Corrected documented role-based snapshot history limits to match backend behavior: citizen users can request up to 90 observations, municipality and analyst users up to 365.
- Added local Docker Compose override support for development-specific runtime settings.

## 2026-05-28

- Improved AI analysis from a single snapshot panel into a dedicated AI workspace:
  - Added state-level and water-region analysis scopes.
  - Packages latest water-source, rainfall, evaporation, confidence, visibility, and regional metadata into role-aware analysis requests.
  - Replaced local/mock analysis behavior with Gemini-backed structured JSON analysis.
  - Added loading, unavailable, and error states for Gemini analysis.
  - Saved AI analysis requests and responses in PostgreSQL per user.
  - Added analysis history browsing so users can review previous Gemini results.
  - Updated the AI panel to render stored analyses as well as newly generated analysis results.
- Refined the AI page layout and copy:
  - Added a left-side scope/history control area and main analysis result area.
  - Added clearer single-state vs water-region controls.
  - Removed redundant role display from the AI page header.
  - Improved empty, waiting, and history states for analysis workflows.
- Continued UI polish across the operational workspace:
  - Improved responsive layout behavior for analysis workflows.
  - Kept page-level controls more focused on selected scope and current result state.
  - Reduced stale or confusing labels around AI role context and result history.
- Added Redis read-through caching for region, snapshot, analytics, source health, and forecast read models with worker cache invalidation after snapshot refreshes.
- Added protected snapshot refresh, Celery task status polling, scheduled Celery beat refreshes, snapshot retention cleanup, and ingestion run status tracking.
- Expanded live environmental ingestion:
  - Fetches Pegelonline W water-level measurements for configured German basin stations.
  - Uses DWD CDC recent hourly data as the primary temperature, humidity, and precipitation source.
  - Falls back to Open-Meteo weather and static environmental readings when external sources are unavailable.
  - Normalizes live water levels against Pegelonline characteristic values when available.
  - Updates or skips existing region/timestamp observations instead of appending duplicate history rows.
- Added snapshot freshness metadata, parsed source badges, source health read models, provider coverage, fallback visibility, and stale region reporting.
- Updated trend calculation to compare each region against its previous observation instead of relying only on absolute threshold rules.
- Added cached Open-Meteo forecast outlooks with snapshot-derived fallback and 48-hour regional pressure estimates.
- Hardened auth handling with backend-provided auth config, structured auth errors, Keycloak role test users, frontend token/session handling fixes, and local auth documentation.
- Expanded the dashboard from five basin proxy regions to all 16 German federal states and bumped frontend and Redis cache namespaces to avoid stale five-region data.
- Improved the operational UI:
  - Integrated the Germany SVG state map with operational coloring and state selection.
  - Added map layer switching for water, rainfall, and confidence emphasis.
  - Added comparison mode, layer-aware regional rankings, and operational filters for elevated, stale, fallback, and low-confidence views.
  - Added water-system focus controls for related states such as Main, Rhine, Elbe, and Weser.
  - Added mobile region detail actions, skeleton states, quick region search, history metric switching, and better panel loading/unavailable states.
  - Simplified header refresh state, improved accessibility labels, and fixed mobile state selection behavior.
- Improved frontend resilience:
  - Added API-aware retry rules and a global workspace error boundary.
  - Added offline cached-data notices and read-model freshness reporting.
  - Added retry-live-data behavior that refetches read models without starting ingestion.
  - Scoped global read-model failures to core state and snapshot data while keeping optional analytics, forecast, source-health, and analysis failures local.
- Updated role-aware snapshot history depth so citizen and analyst users can review up to 90 observations while municipality users can review up to 365 observations.
- Documented the frontend and backend resilience model in the prototype architecture note.

## 2026-05-27

- Added the first Droplet prototype foundation in the existing Vite frontend:
  - TanStack Router route tree with a protected dashboard route and login route.
  - Zustand auth and app stores for selected region, map layer, auth status, and role checks.
  - TanStack Query with localStorage persistence for offline-first server state.
  - Keycloak client helpers plus demo auth mode for local prototype access.
  - Operational dashboard shell with region selection, snapshot metrics, reservoir visualization, history bars, stale data state, and AI analysis panel.
  - Demo data fallback so the frontend remains usable before the backend is running.
- Added the Flask backend scaffold:
  - App factory, API blueprint, CORS, health endpoint, and protected `/api` routes.
  - SQLAlchemy models for regions and reservoir snapshots.
  - Demo seed data and a lightweight reservoir snapshot engine.
  - Keycloak JWT validation helper and role-based route decorator.
  - Analytics summary service and backend-only AI analysis endpoint with local fallback.
  - Celery worker entry point and demo snapshot refresh task.
- Added prototype infrastructure:
  - Root `docker-compose.yml` with frontend, backend, worker, PostgreSQL, Redis, and Keycloak.
  - Dockerfiles/env examples for frontend and backend.
  - Keycloak realm import with `citizen`, `analyst`, and `municipality` roles.
  - Short architecture note in `docs/prototype-architecture.md`.
- Updated the backend PostgreSQL driver pin to a Python 3.14-compatible 3.2.x release for local smoke testing.
- Branded the Vite document shell with Droplet title/favicon and reduced container runtime warnings for the worker.
- Moved the backend fallback SQLite database path to `/tmp` so the non-root container user can run without a database URL.
