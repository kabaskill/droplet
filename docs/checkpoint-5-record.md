# Checkpoint 5 — Map and place discovery

Date: 30 October 2026. Scope: local implementation only; stop before checkpoint 6a. The user approved MapLibre, Protomaps PMTiles, PostGIS, PEGELONLINE and a local nationwide settlement index, with tiles subordinate to useful discovery interactions.

## Delivered

- Local OSM-derived Germany PMTiles, 887,284,596 bytes at zooms 0–12, verified by the PMTiles CLI. MapLibre renders city/waterway geography, clustered individual stations, labels, selected markers and municipality outlines.
- BKG GN250 local autocomplete/fuzzy search for 45,858 localities, with municipality/district/state disambiguation and stable IDs. PostGIS stores transformed points and 10,949 generalized municipality geometries. Imports are atomic, versioned and idempotent; WFS request timestamps and feature ordering do not create false revisions.
- Deterministic 50/100/150 km station selection, source availability/freshness, explicit municipality inclusion, cautious river-name context, manual station choice, and no city-wide gauge aggregation or representativeness claim.
- Four existing measurement layers, per-station source/time/quality details, background acquisition of nearby or manually selected weather stations, source-family cache invalidation and metadata caching. Initial catalogue: 617 valid-reading gauges and 1,703 DWD station entries.
- English/German controls and explanations, keyboard search-result selection and Escape dismissal, mobile map/list layout, station-detail focus and pan, URL selection/Back, saved/default city support with existing auth isolation.

## Verification

- Backend suite: **99 tests**, including radius expansion, empty/stale/unknown-boundary cases, unrelated rivers, zero values, topic isolation, broker failure, Range responses and release hashing.
- Frontend: TypeScript project build, ESLint, **8 localization tests**, production Vite build. Node's module-register deprecation warning and Vite's bundle-size warning remain visible. Main application bundle is about 1.69 MB before gzip; the map worker is a separate ~517 KB asset. This is local functional/performance verification, not a hardware benchmark.
- Live API: Munich accent-folding and typo matching (`Muncen`), duplicate Neustadt names, Hutthurm locality, spatial inclusion for München-Stadt, invalid topic, station details, and PMTiles byte-range 206 response. The sampled local searches took roughly 20–85 ms. Current/stale status is recalculated on cached responses.
- Real sources: repeat national catalogue refresh returned 617 gauges, 1,703 weather stations and 169 rejected gauge records; bounded DWD jobs completed for the initial Munich candidates and manually selected München-Flughafen. Provisional readings, complete rainfall windows and missing unrequested readings remain distinct.
- Browser: desktop national clusters with 617 gauges, production worker/tile loading with no console errors, cluster expansion into labeled individual gauges, municipality outline and station alignment around Munich, English/German switching, temperature layer, manual airport-station acquisition/detail focus, keyboard Enter selection/Escape dismissal, 390×844 mobile layout, mobile search and Passau→Back→Munich selection with the topic retained. Available controls and lists provide a non-hover alternative. The existing state entries remain available.
- The local API/Vite verification processes were terminated during long-running work; restarting them restored reads. The UI displayed its existing stale/error states during that interruption. Development servers were subsequently started independently of command sessions. This was a local process interruption, not a source-data failure.
- Fresh BKG download/import rehearsal succeeded. The first rehearsal exposed a changing WFS response timestamp; the final semantic release hash was then promoted and the identical repeat download correctly returned `unchanged`.
- PostGIS restore tests verified extension/schema idempotency, locality import idempotency and rejection of an incomplete release without replacing the active index, fuzzy/duplicate search, geometry inclusion and spatial indexes. Real saved-city/default API routes were exercised with isolated test identities, including missing auth and cross-user isolation, and rolled back. Existing Keycloak configuration/account data was retained; a new live sign-in flow was not required for this API regression check.
- Recovery: the original PostgreSQL volume remains untouched. All **882** original evidence rows and the existing saved/default place were compared with the pre-upgrade restore and preserved. Private pre-upgrade, intermediate and final backups and isolated restore databases are retained. No primary data was replaced during the restore rehearsal.

See [map discovery](map-discovery.md) for exact sources, attribution, matching semantics, sizes, import commands, release hash, migration and recovery. See [local operations](local-development.md) for service startup. No push, PR, deployment, Jarvis access or checkpoint-6 source integration occurred.

## Limits for review

The GN250 index is scale-selected locality data, not exhaustive address coverage. VG250 boundaries describe municipalities, not necessarily the selected village. Basemap detail stops at zoom 12 and overzooms thereafter; fonts/sprites still use public Protomaps assets, so full offline map rendering is not promised. PEGELONLINE does not cover every river. DWD metadata coverage exceeds downloaded observations; acquisition is bounded and demand-driven. Source timestamps and missing-data messages remain visible. The compact national figures count station availability, never aggregate environmental conditions across a city or state.
