# Environmental source register — checkpoint 1

Checkpoint 4 implementation update: [measured water/weather](measured-water-weather.md) records the enabled temperature/discharge products, expanded gauge coverage, current view/cache contracts and operating limits. The original checkpoint decisions below remain historical context.

28 October 2026 · Proposed bounded selections, subject to the [decision log](checkpoint-1-record.md). This register narrows the [research catalogue](environmental-data-research-2026-10-28.md); it does not declare future integrations complete. Official documentation below was checked during checkpoint 1 unless explicitly attributed to the earlier sample inspection. No production source import was performed.

Checkpoint 3 operational decisions and their implementation boundaries are recorded in the [foundation policies](environment-foundation.md#jobs-policies-and-bounded-queries); they supersede the unresolved retention/cache proposals below. Source-specific rights, sample and field-validation gates remain open.

Each source slice must retain the exact documentation/product version, attribution and actual first/last usable timestamps per imported series. Dataset-wide coverage is not a promise for every German station, place or parameter. Proposed polling is Droplet policy, not provider publication cadence. Unresolved fields block the corresponding finding, not unrelated sources.

## S1 — PEGELONLINE

**Selected:** stable REST v2 station discovery; `W` gauge height and optional `Q` discharge; UUID, coordinates/water body, unit, timestamp, source flags, gauge zero and compatible `MNW`, `MW`, `MHW` references with periods/validity. Exclude forecast `WV`, navigation-depth products and HyDAS from the initial implementation.

**Route and rights:** unauthenticated [REST API documentation](https://pegelonline.wsv.de/webservice/dokuRestapi), station metadata/current measurements and `/stations/{uuid}/{W|Q}/measurements.json`; use offset-bearing JSON timestamps. [Provider terms](https://pegelonline.wsv.de/gast/nutzungsbedingungen) specify DL-DE Zero 2.0. Keep WSV/PEGELONLINE source links for traceability.

**Cadence/coverage:** series-specific measurement interval (`equidistance`); REST offers a rolling 31 days. Federal-waterway stations do not cover all rivers. Preserve valid stored history. Current code has 15 reviewed gauge mappings and no suitable Erfurt/Gera mapping; that is not nationwide city coverage.

**Proposal:** poll current data every 30 minutes initially; retain the existing 2-hour stale boundary until validated per product. Preserve the current 395-day observation-retention baseline pending checkpoint 3 review.

**Open:** audit Q coverage/quality, reference compatibility and station changes with recorded samples in checkpoint 4. Never infer depth, a shipping restriction or universal environmental harm from low gauge height.

## S2 — DWD CDC

**Selected:** hourly station precipitation `R1`/`QN_8` and 2 m air temperature `TT_TU`/`QN_9`; station ID, observation time, units, station configuration and source quality. Retain complete 24-hour rainfall windows. Humidity, wind, radar, MOSMIX forecasts and CAP warnings are outside the initial subset.

**Route:** [precipitation product description v24.03](https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/hourly/precipitation/DESCRIPTION_obsgermany_climate_hourly_precipitation_en.pdf) and [air-temperature product description v24.03](https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/hourly/air_temperature/DESCRIPTION_obsgermany_climate_hourly_air_temperature_en.pdf); download station metadata and `recent/` ZIPs, with versioned `historical/` archives for checked data. [CDC terms](https://opendata.dwd.de/climate_environment/CDC/Nutzungsbedingungen_German.pdf) specify CC BY 4.0; attribute Deutscher Wetterdienst, link the product/licence and describe transformations.

**Cadence/coverage:** these recent products update daily through yesterday, covering a rolling 500 days; historical products update annually. Recent values have incomplete quality checks. Germany's station network has variable per-station history and metadata changes; inspect actual coverage before offering ranges. Hourly sampling does not imply live publication.

**Proposal:** daily conditional checks with bounded retries and a daily metadata check; retain 36-hour age handling initially, with publication lag validated before expansion. Keep rain/temperature timestamps separate.

**Open:** audit source timezone/window semantics, missing codes, temperature statistic and corrections across recent/historical overlap. Validate temperature-station matching independently of the existing 50 km rainfall candidate limit. No climate anomaly claim without a separate approved baseline.

## S3 — UBA air quality

**Selected:** PM2.5, PM10, NO2 and O3 observations; official LQI where its documented assessment applies. Preserve pollutant/component IDs, source units, averaging intervals, station setting/type, coordinates, per-pollutant times and provisional/final flags. Exclude the retired custom air score and model fallback.

**Route and rights:** [official API entry point](https://luftdaten.umweltbundesamt.de/) links [v4 documentation](https://luftdaten.umweltbundesamt.de/api/air-data/v4/doc). The [official catalogue](https://data.gov.de/suche/daten/luftdaten-deutschland-api-air-data-germany-api?ids=9af90d3c-5cfa-41b9-af4e-c0a6000a83a0) identifies DL-DE BY 2.0; preserve UBA/provider attribution and modifications. The documentation shell exposed no endpoint schema in this browser read; validate current endpoint fields in 6a rather than treating old adapter code as authority.

**Cadence/coverage:** hourly/daily/annual products, depending on pollutant/statistic. Catalogue narrative says data since 2016 and current-year data provisional, finalized the following June; its structured period ends in 2023. Record this metadata discrepancy and audit actual series ranges. German stations have incomplete and uneven pollutant coverage.

**Proposal:** hourly observation checks, daily station metadata checks; recheck revisions. Provisional 3-hour freshness budget applies only to confirmed hourly products; daily/rolling assessments need their own policy.

**Open:** source averaging definitions, representative-station rules, current API schema, correction windows and range limits. No city-wide measurement inferred from a nearby roadside station.

## S4 — EEA reporting (two separate products)

**Selected bathing subset:** German designated sites, annual classification, reporting season, assessment basis, site IDs/coordinates and missing-class reasons. [2025 release metadata](https://sdi.eea.europa.eu/catalogue/datahub/api/records/070d9baa-448d-4168-8514-7dadb3ad876d/formatters/xsl-view?approved=true&language=eng&output=pdf) identifies release `eea_t_bathing-water-status_p_1990-2025_v01_r00`, Excel downloads, CC BY 4.0 (DG ENV/EEA), 2025-season data and some history since 1990. This is annual context, not current bathing permission. Exact German record counts/history remain unaudited.

**Selected water-quality subset:** German river monitoring sites and nitrate individual samples, retaining substance/species, units, methods/fractions and reporting limits. Keep annual aggregates separate; no water-body ecological/chemical-status import is selected. [Waterbase collection](https://www.eea.europa.eu/en/datahub/datahubitem-view/fbf3717c-cd7b-4785-933a-d0cf510542e1) lists the 2026 release, published 7 July 2026, overall coverage 1900–2025, CSV/SQLite and Discodata. [Release metadata](https://sdi.eea.europa.eu/catalogue/datahub/api/records/82e194cc-2506-411c-b341-9eb50b6ad5e0/formatters/xsl-view?approved=true&language=eng&output=pdf) specifies CC BY 4.0 with EEA attribution.

**Proposal:** weekly release-metadata checks; immutable release imports. Annual publication is an expectation, not a fixed promised day. Preserve imported report versions independently of high-frequency retention. Report year and latest known release status replace live freshness labels.

**Open:** before large downloads in 6b, inspect bounded German samples, actual nitrate codes/units, licence on the delivered bundle, duplicate/site joins and classification basis. If the selected nitrate subset is empty or unusable, report that dependency for review rather than silently importing every parameter. No nationwide sample count or uniformly deep history is claimed.

## S5 — WasserBLIcK drinking-water exceedance report

**Selected:** the supplied workbook's `Überschreitungen` sheet: reporting year/type, supply/reporting area ID/name, municipality codes, parameter/unit, maximum/median where defined, analysis/exceedance counts, point coordinates with verified CRS. Exclude volume calculations until the column's definition and scale are documented.

**Evidence/access:** the earlier [sample inspection](environmental-data-research-2026-10-28.md#workbook-sample-changes-the-drinking-water-assessment) recorded 2,856 rows including headers, 20 columns, and seven inspected data rows. It did not audit full coverage. [Bundestag response 21/5463, p. 2](https://dserver.bundestag.de/btd/21/054/2105463.pdf) describes 2020–2024 state reporting and links the [archive](https://www.wasserblick.net/servlet/is/246968/Trinkwasser.zip?command=downloadContent&filename=Trinkwasser.zip). No reliable automated retrieval or redistribution permission is established yet.

**Cadence/coverage:** historical exceedance reporting; source publication schedule unknown. Neither absent rows nor geographic proximity establish compliance or household supply. Multiple municipality codes and leading zeroes must survive normalization. Coordinate points are not boundaries.

**Proposal:** configurable local import path/URL with file hash, schema version and atomic release promotion; weekly conditional upstream checks only once a supported route is established. Store last check/import separately from year. Keep the previous release after invalid/failed updates.

**Open:** portable source copy/route, resource reuse rights, field definitions/units, row identity, CRS, actual year/geographic completeness and count semantics. Resolve in 6c; the original Downloads path must never be a runtime dependency.

## S6 — UFZ Drought Monitor

**Selected conditionally:** numerical v2 topsoil SMI (0–25 cm); deeper-soil SMI as deliberate detail, with actual depth. Keep model version, grid/CRS, reference period, product date and averaging window. Plant-available water is not selected initially.

**Route/coverage:** [official product and download page](https://www.ufz.de/index.php?de=37937) links current NetCDF data for the last 14 days and historical monthly SMI for 1950–2024. It describes daily updates, the 2025 method change, 14-day averaging, reference 1974–2023, and approximately kilometre-scale Germany coverage. These history resolutions must remain distinct; exact delivered grid/time metadata still needs inspection.

**Rights:** the page permits graphics for research/scientific and editorial use with its attribution. It does not settle general app redistribution of selected numerical data. **Publication remains blocked on documented product rights.** Do not scrape a graphic as a substitute.

**Proposal:** daily checks after rights/access validation; tentative 48-hour product-age limit, not a sensor freshness claim. Keep model versions distinct.

**Open:** supported numerical retrieval, reuse permission, exact grid/depth/window semantics and current-versus-monthly comparability in 6d. No groundwater or household supply inference; unresolved rights require an explicit user deferral at that checkpoint.

## Operational policies requiring checkpoint 3 review

The polling suggestions above are proposed defaults. Use bounded timeouts/backoff and per-product locks; no interactive API request fetches upstream. Budget total archive size and request frequency against source limits after sample validation. Record actual publication lag and last validation failure before tuning schedules.

Preserve valid baseline history and the existing 395-day measured-data policy until a reviewed migration changes it. Proposed new measurements initially follow that horizon, subject to storage/range review. Versioned reports, corrections needed for reproducible exports, source metadata and model versions do not inherit blanket observation deletion. Raw artifact retention/size limits are unresolved; do not promise indefinite raw retention. Existing API range limits remain the compatibility floor; professional caps and aggregation policies are decisions, not provider guarantees.

This register selects useful subsets for review. It does not approve unknown rights, an unaudited geographic join, a replacement map, or any source described as conditional.
