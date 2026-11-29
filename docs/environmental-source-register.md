# Data sources

This page records the integrations configured in the repository. Provider availability and station coverage can change; inspect `/api/v1/sources` and `/api/v1/coverage` for the imported data. Schedules are Droplet settings, not guarantees of provider publication.

```mermaid
flowchart LR
    Rivers[PEGELONLINE] --> Observations[Observation store]
    Weather[DWD CDC] --> Observations
    Air[UBA Luftdaten] --> Observations
    Names[BKG GN250] --> Places[Place index]
    Boundaries[BKG VG250] --> Places
    OSM[OpenStreetMap and Protomaps] --> Tiles[PMTiles basemap]
```

## PEGELONLINE

- Products: REST station catalogue, `W` gauge height and optional `Q` discharge.
- Metadata: station UUID, river, coordinates, sampling interval, source flags, gauge zero and published characteristic values.
- Current adapter: seven-day batches, 31-day retrieval window and one-day incremental overlap. Earlier stored history is retained.
- Default check: hourly at :15, Europe/Berlin. Current-reading budget: two hours.
- Catalogue licence: DL-DE Zero 2.0. Credit WSV/PEGELONLINE and retain source links.
- Limits: federal waterway coverage does not cover every river; height is not depth.

Source: [PEGELONLINE API](https://pegelonline.wsv.de/webservice/dokuRestapi), [licence](https://www.govdata.de/dl-de/zero-2-0).

## DWD Climate Data Center

- Products: hourly precipitation and two-metre air temperature, from recent and historical station archives.
- Metadata: station ID/location, source quality flags and archive hash.
- Current adapter: batches up to 500 days, a retrieval bound of about five years and seven-day incremental overlap. Recent records are provisional; checked historical archives take precedence where they overlap.
- Default check: 03:45 and 15:45, Europe/Berlin. Current-reading budget: 36 hours.
- Catalogue licence: CC BY 4.0. Credit Deutscher Wetterdienst and identify normalization.
- Limits: hourly observations may be published later; per-station history and location metadata vary.

Source: [DWD CDC](https://opendata.dwd.de/climate_environment/CDC/), [licence](https://creativecommons.org/licenses/by/4.0/).

## UBA Luftdaten

- Products: v4 station catalogue and air-quality records for PM2.5, PM10, NO2 and O3, with source category/component flags.
- Metadata: station setting/type, pollutant windows, provisional status and incomplete coverage.
- Current adapter: grouped day-sized requests, a retrieval bound of about five years and three-day overlap. Source time is fixed CET, converted to UTC.
- Default check: hourly at :35, Europe/Berlin. Current-reading budget: three hours.
- Catalogue licence: DL-DE BY 2.0. Keep UBA and network attribution.
- Limits: pollutant coverage varies; an official category and an individual pollutant are different products.

Source: [UBA Luftdaten](https://luftdaten.umweltbundesamt.de/), [licence](https://www.govdata.de/dl-de/by-2-0).

## Geography and basemap

BKG GN250 supplies names/points; VG250 supplies municipality geometry. Keep the BKG attribution and DL-DE BY 2.0 notice. The imported releases and hashes, rather than a fixed documentation count, identify local coverage.

The basemap uses OpenStreetMap-derived Protomaps tiles. Keep OSM/Protomaps attribution visible. The tile file does not supply environmental evidence.

Sources: [GN250 download](https://daten.gdz.bkg.bund.de/produkte/sonstige/gn250/aktuell/gn250.utm32s.csv.zip), [VG250 service](https://sgx.geodatenzentrum.de/wfs_vg250?service=WFS&request=GetCapabilities), [OSM attribution](https://www.openstreetmap.org/copyright), [Protomaps downloads](https://docs.protomaps.com/basemaps/downloads).

## Not implemented

Earlier plans discussed EEA bathing/water-quality reports, WasserBLIcK drinking-water exceedances and UFZ drought-model data. There are no active adapters for these in the current source runner. Their retrieval, reuse rights, field meanings and geographic matching need separate review before implementation. An absent report must not be interpreted as safe water; a drought model must not be labelled a sensor measurement.

Source configuration lives in [catalog.py](../backend/platform/catalog.py); acquisition limits live in [adapters.py](../backend/platform/adapters.py).
