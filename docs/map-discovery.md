# Place search and map discovery

The map loads selectable BKG place labels for the visible area. Clicking a label opens the same overview as search. It shows one canonical name per municipality; neighbourhoods and villages remain searchable and become visible when selected. Use the sidebar search to select a place by keyboard.

Topic controls filter station markers and select the corresponding sidebar reading. A ring marks the selected station. A faint fill and dashed line show the municipality when a boundary exists. The expandable map key explains colours and dated readings.

Droplet searches a local German place index. It does not send typed place names to an external geocoder.

Station data is loaded for the selected place, and its markers appear only after selection. Panning alone does not populate the map with unrelated stations. Station labels are restricted to active/hovered source context. Topic-specific municipality summaries are bounded and cached; unknown, stale and missing evidence remains distinct rather than receiving an invented condition. The All view does not manufacture an overall score.

Hover a marker for a preview. Click or tap to pin it. View station opens details; View trends keeps that exact station, including when no city is selected. On narrow screens the preview appears below the map. Station topic colours identify measurement types, while municipality status colours describe supported conditions. Previews keep reading times and mark old readings.

## Geographic data

BKG GN250 supplies place names, aliases and points. VG250 supplies generalized municipality boundaries. GN250 source coordinates are transformed from EPSG:25832 to EPSG:4326. AGS codes retain leading zeroes. Place IDs are `bkg:<NNID>`; map tile IDs are not observation identities.

These catalogues have a fixed map scale. They are not address search and do not guarantee every hamlet or neighbourhood has a distinct boundary. Missing AGS matches leave the boundary unknown.

## Selecting stations

```mermaid
flowchart TD
    Query[Place name] --> Search[Normalize text and search with pg_trgm]
    Search --> Place[Selected BKG place]
    Place --> Nearby[Read active stations within 150 km]
    Nearby --> Radius[Start each topic at 50 km]
    Radius --> Enough{At least three current candidates?}
    Enough -->|No, below 150 km| Expand[Expand by 50 km]
    Expand --> Enough
    Enough -->|Yes, or limit reached| Rank[Rank stations and keep up to 30]
    Rank --> Reading[First candidate with a stored reading]
```

Current readings rank ahead of stale ones. Ranking then considers municipality inclusion, distance and topic-specific context. Rivers favour a named river found inside the municipality. Air ranking also considers the 50 km range and background stations. The response preserves station identity, age, distance and known municipality inclusion.

This is a nearby-station selection rule, not interpolation or a measured city average. The returned `representative` flag is false.

## Map rendering

MapLibre reads a local Protomaps PMTiles extract through `/api/discovery/basemap.pmtiles`. The browser requests only needed file ranges. The map keeps waterways, boundaries and place labels visible; markers represent stations and clusters count stations. Source inspection highlights the station behind a reading.

The default archive path is `.local-data/maps/germany.pmtiles`, overridden by `GERMANY_PMTILES_PATH`. Fonts and sprites use Protomaps assets, so the map is not fully offline. Missing tiles do not remove search or stored readings.

## Prepare geographic assets

After [local setup](local-development.md) and migrations:

```sh
.venv/bin/python -m backend.services.discovery_download .local-data/geography
.venv/bin/python -m backend.services.place_import .local-data/geography
```

The import validates inputs, records hashes and promotes the geographic release transactionally. Review unexpected source/count changes before accepting a new release.

Install `pmtiles` separately. Choose an available dated Protomaps build and replace `YYYYMMDD` below; old builds may no longer be hosted.

```sh
mkdir -p .local-data/maps
build_date=YYYYMMDD
pmtiles extract "https://build.protomaps.com/$build_date.pmtiles" .local-data/maps/germany.pmtiles --bbox=5.8,47.2,15.1,55.1 --maxzoom=12 --dry-run
pmtiles extract "https://build.protomaps.com/$build_date.pmtiles" .local-data/maps/germany.pmtiles --bbox=5.8,47.2,15.1,55.1 --maxzoom=12 --download-threads=2
pmtiles verify .local-data/maps/germany.pmtiles
```

The bounding box includes border context and is not polygon-clipped to Germany. Higher zooms overzoom the extract. Tile size varies by build; review the dry run and available disk space first.

Attribution and source URLs are listed in the [source register](environmental-source-register.md). Search, ranking and cache code: [repository](../backend/repositories/discovery.py), [routes](../backend/api/discovery_routes.py).
