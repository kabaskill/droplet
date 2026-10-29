# Measured water and weather — checkpoint 4

Implemented locally on 29 October 2026. This extends the [checkpoint-3 foundation](environment-foundation.md); no new provider family, forecast, map renderer or professional entitlement is introduced. Verification is in the [checkpoint record](checkpoint-4-record.md).

## Source selection and meaning

PEGELONLINE retains each discovery area's reviewed primary gauge and adds up to four nearest valid gauges on the same named river within 50 km of its discovery point. The primary can be an additional fifth option. UUID, coordinates, river match, unit and current W measurement must validate. The selector changes the detailed gauge only; it does not change the saved/default discovery place. Coverage is deliberately bounded, not a complete national station catalogue or a claim about the whole state. Thüringen still has no verified water gauge.

The optional Q series supplies discharge in m³/s, with its own observation timestamp and source flags. Missing or invalid Q does not remove valid W. Gauge level is height above a station datum, never river depth. Published MNW/MW/MHW values and periods support comparisons; MNW/MHW are historical mean low/high-water references, not navigation or safety thresholds. Tidal gauges retain their special explanation and do not produce the non-tidal comparison finding. Source state flags are not quality certification. These fields and the station UUID/series interfaces are documented by [PEGELONLINE's REST API](https://pegelonline.wsv.de/webservice/dokuRestapi). Public source references and links are visible without sign-in, as agreed in checkpoint 1. Attribution remains PEGELONLINE / WSV; the [source register](environmental-source-register.md) records reuse terms.

DWD `hourly/air_temperature/recent`, parameter `TT_TU`, supplies hourly air temperature at 2 m in °C. `QN_9` is retained as a source flag; recent records remain provisional. Archive publication is daily, not live. Canonical timestamps are UTC and each value keeps its own timestamp; UI dates use the user's display timezone independently of language. Missing humidity does not invalidate temperature. These meanings follow the [DWD product description](https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/hourly/air_temperature/DESCRIPTION_obsgermany_climate_hourly_air_temperature_en.pdf). DWD is credited under [CC BY 4.0](https://opendata.dwd.de/climate_environment/CDC/Nutzungsbedingungen_German.pdf); the interface explains the normalization.

Each temperature job considers the nearest four stations within 50 km and selects the first with usable observations. Rainfall and temperature stations may differ. No interpolation, humidity product, radar estimate, daily temperature mean or forecast is added. Existing rainfall still requires a complete 24-hour window.

## Ingestion, history and cache policy

| Product | Check schedule | Current evidence limit | Import scope |
| --- | --- | --- | --- |
| W and optional Q | 30 minutes | 2 hours, independently | Current point at each selected gauge |
| DWD rainfall | Daily | 36 hours from window end | Existing complete 24-hour window |
| DWD temperature | Daily | 36 hours from measurement | Up to 48 hours ending at the latest source timestamp, ignoring records older than 84 hours at retrieval |

The temperature overlap rechecks recent corrections; it is not a full archive backfill. Missing/conflicting hours remain gaps, zero and negative temperatures remain valid, and future timestamps beyond five minutes are rejected. Corrections append immutable revisions; repeated identical records are idempotent. Coordinates, station identity, unit/statistic and height are part of series identity. A station change preserves old temperature history as a separate segment.

All three jobs use independent product locks, bounded HTTP attempts and short serialized persistence transactions. Temperature uses an 8-second request timeout, two retries with backoff, and Celery soft/hard limits of 1,200/1,230 seconds. It refreshes the station catalogue on each run and shares downloaded station products within that run. W/Q retains the 300/330-second task limits; rainfall retains 1,200/1,230 seconds. Failed topics keep earlier dated evidence and expose their own source-check status. Interactive API requests never retrieve upstream data.

Compatibility water/rainfall observation retention remains 395 days by default. Typed W/Q/temperature revisions, metadata and hashes are retained independently without automatic deletion. Original selected records expire after 30 days, including Q; whole ZIP archives are not retained. The `retentionDays` policy value is not a typed-revision purge. Daily/hourly chart buckets keep the last temperature or Q point with its actual timestamp, not an average. W buckets retain last/min/max and evidence references. Charts leave gaps and do not connect distinct series. Old and new history availability reflects actual imports; selecting a year does not imply a year exists.

Public recent history remains fixed to the last 24 hours. Signed-in history remains bounded to 31 days hourly or 366 days daily. Added routes under `/api/water`: `/regions/<id>/gauges`, `/gauges/<uuid>`, `/gauges/<uuid>/recent` and authenticated `/gauges/<uuid>/history`. Region histories also include temperature and primary-gauge discharge. Existing authenticated details and saved-place routes retain their access checks.

Cache identities now include relevant family counters: metadata alone for metadata, metadata/water for gauge views and gauge history, and metadata/all active families for composed region views/history. A temperature correction refreshes composed views while keeping a valid gauge-only cache. Association changes invalidate dependent metadata globally. Namespace rotation after restore and the 60-second Redis TTL remain unchanged. Freshness is recalculated on cache hits; refreshing a cache cannot refresh the source evidence. The view contract is `water-weather/3`, interpretation `measured-findings/2`, API envelope `environment/1`; new scalar normalization is `weather/1`.

## Interface and known limits

The overview has three compact slots: one gauge comparison/change, complete rainfall, and hourly temperature. Missing/stale evidence becomes a dated availability message rather than a numeric headline. Water/weather details open deliberately and contain sources, quality, reference periods, independent timestamps and short charts. Gauge/history loading and errors are localized per panel, with retry controls. English and German use the same canonical evidence.

The existing map and state discovery IDs remain. Additional gauges are available through details, not new map layers. Q is available at only some selected gauges. Temperature coverage can change as source stations become unavailable; daily publication often leaves only one or two points in the public 24-hour window. There are no current official safety restrictions or uniform state-wide measurements inferred from these observations. The usability review at this checkpoint precedes the map decision and later provider integrations.
