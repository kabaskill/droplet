# Environmental evidence and finding contract — proposal v1

28 October 2026 · Checkpoint 1 review specification, not a migration or implemented API.

Checkpoint 3 implements the compatible measured-data subset and additive typed storage described in the [foundation record](environment-foundation.md). The future-source examples below remain contracts, not claims of enabled integrations.

Companion documents: [experience](environmental-experience.md), [sources](environmental-source-register.md), [decisions and verification](checkpoint-1-record.md).

## Boundaries and existing data

The active application uses `WaterObservation`, `RainfallObservation` and `SavedPlace`, additive water migrations, stored-data read assembly, and Celery water jobs. Water uniqueness currently includes a discovery region; historical gauge series already distinguish datum metadata. The active routes do not use the retired computed snapshots or Redis response cache. Existing accounts, history and saved/default-place links are inputs to the transition, not disposable seeds.

Propose typed source-family records behind a common provenance envelope. Do not turn this envelope into a universal untyped metric table. Checkpoint 3 chooses additive tables/migrations after review. Preserve old IDs and route compatibility until clients are migrated. Where old readings lack quality/revision metadata, record `unknown` and `legacy_import` provenance; do not manufacture raw payloads or claim historical values were fully checked.

## Evidence identity and common envelope

| Field | Proposed type and invariant |
| --- | --- |
| `evidenceId`, `revisionId` | Stable namespaced string identity plus immutable revision identity. A correction creates a new revision, records `supersedes`, and invalidates dependent findings. |
| `sourceId`, `productId`, `releaseId` | Source/product registry keys; release ID or content hash. Unknown provider release date stays null. URLs are references, not primary keys. |
| `entityId`, `seriesId` | Source entity identity; series includes parameter, unit, time statistic, station configuration and relevant datum/model version. Independent of cities and discovery states. |
| `kind` | Discriminated union: `observation`, `model`, `forecast`, `annual_assessment`, `reported_exceedance`, or future `official_restriction`. Never reinterpret one kind as another. |
| `time` | Kind-specific instant, interval, season or reporting year. UTC ISO timestamps with offset; date-only values and year precision remain date/year values. Preserve source timezone and original timestamp representation. |
| `geography` | Entity geometry/reference, CRS, geographic scope, metadata version and effective dates. Point, cell, site, water body, supply/reporting area or discovery area remain distinct. |
| `quality` | `provisional`, `validated`, `unknown` or `rejected`, plus original flags and adapter mapping version. `revised` is a separate revision state, not a quality grade. Reject non-finite and boolean numeric values. |
| `valueState` | `present`, `missing`, `below_detection_limit`, `below_reporting_limit`, or `not_applicable`. A missing reason accompanies null. A censored result retains operator and limit value/unit; it is never zero. |
| `provenance` | Source record IDs/URLs, original units/values, payload/file hash, raw-record locator, retrieval time, publication time if supplied, ingestion run and normalization version. Keep the original artifact where rights permit; otherwise document the audit limitation. |
| `reuse` | Registry licence/version, attribution, permitted product use and verification date; unresolved reuse blocks publication of the affected source. |

Separate four clocks: observed/valid/reporting time, source publication time, successful retrieval/check time, and response build time. Store failed attempts separately from last success. An HTTP 304 updates check time only. A recent build never makes old evidence current. Future measurement timestamps beyond configured clock tolerance are quarantined, not silently clamped to now.

Logical idempotency keys:

- Gauge/weather/air: source + entity + parameter + statistic/window + observation instant/window + series configuration. A changed value at that key is a revision, not a second measurement.
- Model: source + model/run/version + cell + depth + parameter + valid window; preserve original product date and reference period.
- Forecast (contract only, not selected): model/product + issue/run + entity + valid interval + parameter + member/quantile. A new issue does not overwrite earlier forecasts.
- Annual assessment: source + dataset release + site/water-body ID + reporting year + assessment basis. Keep logical cross-release identity so corrections can be followed.
- Exceedance: file release + source record ID, or a documented key of reporting year/type, supply area, parameter and applicable report dimensions. Do not blindly deduplicate identical-looking rows before the provider's row semantics are established. Preserve row locators and content hashes.

## Typed payloads and comparability

| Family | Selected values and indispensable context | Comparison restrictions |
| --- | --- | --- |
| Gauge observation | Height `levelCm`; optional discharge `dischargeM3s`; station UUID, water-body ID, gauge zero with vertical datum/effective dates, source condition flags; references with code/value/unit/statistic/period/validity | Height is not depth. Compare change only within the same compatible gauge/datum series. Reference must use the same unit/datum and a documented definition. Tidal gauges do not inherit non-tidal low/high rules. |
| Weather observation | Precipitation increments in mm, interval boundaries/completeness and quality flags; air temperature in °C, 2 m measurement height and source statistic; station configuration | Sum only non-overlapping valid precipitation intervals. A 24-hour total requires 24 complete one-hour intervals; never sum overlapping rolling totals. A temperature point is not a daily mean, maximum or anomaly. |
| Air observation/assessment | Pollutant code, µg/m³ where source-compatible, averaging start/end/statistic, station setting/type, provisional flag; official LQI record and method version if supplied | No hourly/daily interchange; no gas-unit conversion without required physical metadata. An official LQI is a separate source assessment, not a Droplet cross-topic score. Do not infer a full-station assessment from one available pollutant. |
| Model soil moisture | Model/version/run, cell and CRS, grid resolution, depth range, reference period, averaging interval, product date, dimensionless SMI and source classification definition | Never call it a measured groundwater level. Different depths, grids and model versions form separate series. Apply official categories only after verifying the selected numerical product matches the published method. |
| Annual bathing assessment | Site ID, season/year, official class or unclassified reason, assessment period/basis, release/version | Multi-season class is not today's measurement, permission or safety advice. Restriction status is a separate nullable record, not a default false. |
| Water-quality sample | Site/water-body ID, parameter identity/species, sample date, unit, fraction/method, detection/reporting limits, release/version | Nitrate as NO3 and nitrate as N differ; do not combine without a documented conversion. Samples and annual aggregates stay in separate record types; never silently derive an official class. |
| Reported exceedance | Reporting year/type, area and municipality identifiers, parameter, original unit, maximum/median when defined, analysis and exceedance counts, versioned row identity | Preserve count denominator scope. Missing rows do not establish compliance; counts do not identify affected households. Exclude unclear volume fields from calculations. |

Source-defined missing sentinels are decoded before unit conversion. Preserve genuine zero, including zero rain and zero gauge height; negative gauge heights and subzero temperatures can be valid. Values outside a documented domain are flagged/quarantined, not clipped. Unknown units prohibit calculation but do not destroy the original report.

## Places and source relationships

`Place` has a stable internal ID, kind (`city` or `discovery_area` initially), display names, country/admin identifiers, representative point and optional boundary with provenance/version. A city identity must not depend on map renderer feature IDs. Existing state/discovery IDs remain resolvable aliases, not silently converted into cities.

`SourceEntity` separately describes `gauge`, `weather_station`, `air_station`, `grid_cell`, `bathing_site`, `water_body`, or `supply_reporting_area`. Provider IDs are strings, preserving leading zeroes. Coordinates need an explicit CRS. A report's point geometry is not a supply boundary.

`PlaceSourceAssociation` contains `associationId`, `placeId`, `entityId`, topic, method (`reviewed_link`, `official_identifier`, `boundary_intersection`, `representative_nearby`), geographic scope, distance where meaningful, evidence reference, version, effective interval, and state (`verified`, `ambiguous`, `unavailable`, `retired`). Record candidate IDs and a reason for ambiguous/unavailable relationships. No numeric confidence score.

- Gauge assignment requires the relevant water body and reviewed identity; nearest point alone is insufficient.
- Weather proximity uses a documented maximum distance and station metadata; the current 50 km rainfall limit is a compatibility starting point, not a universal rule.
- Air selection considers setting and pollutant coverage, then distance; roadside observations retain their roadside scope. Multiple plausible representatives remain explicit choices.
- Model selection identifies the cell containing the chosen point or a separately specified polygon aggregation. A city centroid cell is not a city-wide observation.
- Bathing-site identity is explicit. A municipality code may establish reporting-area association, never household supply certainty. Multiple codes become a relation preserving original text; never split them into new reports or duplicate aggregate counts.
- Preserve `SavedPlace.user_subject` and existing region links. Add an alias to the same discovery area. If a later city mapping is ambiguous, keep the old selection and offer candidates. Do not automatically migrate a favorite to a different station or delete it.

## Deterministic findings

Proposed `Finding` shape:

```typescript
type FindingEnvelope<Code, Params> = {
  findingId: string; code: Code; params: Params;
  placeId: string; associationRefs: string[];
  evidenceRefs: { evidenceId: string; revisionId: string }[];
  interpretationVersion: string; viewVersion: string;
  eligibility: "current" | "historical_context";
  quality: "provisional" | "validated" | "unknown";
  evaluatedAt: string; validUntil: string | null;
};
```

`Code` and `Params` form a discriminated union with validation per rule, not arbitrary strings/JSON. `params` hold finite numbers, ISO timestamps, source entity IDs, controlled reference/category codes and units. Display names resolve from metadata. Complete EN/DE sentences live only in UI catalogues; the API never persists translated prose. Localized reference explanations accompany original proper names.

Proposed rule version `environmental-findings/1`; code names are a design contract:

| Code | Typed parameters (besides entity/source refs) | Minimum evidence and fallback |
| --- | --- | --- |
| `gauge.below_reference_with_change` | `levelCm:number`, `referenceCode:ReferenceCode`, `referenceCm:number`, `differenceCm:number`, `deltaCm:number`, `from:Instant`, `to:Instant`, `elapsedHours:number` | Valid current reading strictly below the non-tidal compatible reference, and same-series baseline nearest to 24 h earlier within ±1 h. Use actual elapsed time; tie chooses earlier timestamp. Missing baseline → reference-only code; missing reference → change-only or reading-only. At/above reference uses the general comparison code with a separate change finding in detail. |
| `gauge.reference_comparison` | Level/reference/difference, reference period and observed time | Compatible documented reference; operator (<, =, >) explicit. A below-MNW statement needs MNW, not MW relabelled as low water. |
| `gauge.change` / `gauge.reading` | Change parameters or level/time | Fresh usable observation; change additionally requires compatible baseline. Delta 0 means unchanged. No threshold implies no low/high interpretation. |
| `weather.precipitation_window` | `totalMm:number`, `from:Instant`, `to:Instant`, `hoursCovered:24` | Complete contiguous validated-for-use increments at one station; zero is an exact numeric result, not missing-data text. Provisional source quality remains visible. |
| `weather.temperature` | `temperatureC:number`, `observedAt:Instant`, `statistic:Code` | One usable source reading with known statistic; no “unusually warm” claim without a separate baseline. |
| `air.pollutant` / `air.official_assessment` | Pollutant/value/unit/window, or official category/method code/window | Correct source pollutant/window or full official assessment record; keep partial coverage visible. No synthesized LQI. |
| `soil.model_context` | SMI/category, depth, window, product date, model/reference IDs | Verified reuse, exact cell match, compatible model metadata and source category method. Always labelled model output. |
| `bathing.annual_class` | `reportingYear:Year`, `class:BathingClass`, `basisRef:ID` | Verified site/year/release and assessment basis; eligibility `historical_context`, even if downloaded today. |
| `drinking.reported_exceedance` | `reportingYear:Year`, `parameterCode:Code`, `analysisCount:int`, `exceedanceCount:int`, `reportType:Code` | Defined count semantics, valid area association, release/row provenance; counts nonnegative and exceedances ≤ analyses if they share a denominator. No ratio when denominator is absent or zero. |

Availability notices are separate from substantive findings: codes `evidence.missing`, `evidence.stale`, `place.ambiguous`, `source.update_failed`. Their parameters identify affected topic, last evidence time, reason and candidate IDs as appropriate. They do not assert environmental conditions. `source.update_failed` can coexist with current evidence until its freshness limit; it must not suppress healthy topics.

Freshness policy is per product, not per cache: proposal retains the baseline's 2-hour gauge and 36-hour CDC-window limits, with precise `age <= limit` boundary semantics. Future air/model limits await source validation. Annual datasets carry reporting year, known release currency and check status, never a green “live” badge. `validUntil` is the next age transition or relevant validity end; responses re-evaluate at that boundary even without ingestion. Stale source values remain in details as dated history but leave current-condition ranking.

## Acceptance examples

**All `example:*` records are invented, documentation-only fixtures.** They express contract review cases, not source samples or executable seed data. Example evaluation clock is `2026-10-28T10:30:00Z`.

| Evidence IDs | Complete relevant fixture facts |
| --- | --- |
| A1 | `example:association-passau-gauge-a`, verified reviewed link to example gauge A and example river; scope individual gauge, version 1. |
| A2 | `example:association-passau-weather-b`, verified representative-nearby example weather station B; scope station, version 1. |
| W0 / W1 | `example:water-0@1`: 402 cm, `2026-10-27T10:00Z`; `example:water-1@1`: 394 cm, `2026-10-28T10:00Z`. Same example gauge A, non-tidal, same datum `example:datum-a@1` valid since 2019-11-01, quality provisional. Example PEGELONLINE product, source links resolved through the register. |
| R1 | `example:reference-mnw@1`: MNW = 404 cm, source definition mean low-water level, reference period 2006-11-01–2015-10-31, same gauge/datum, valid for W1. Example metadata only. |
| P1 | `example:rain-window@1`: 24 distinct consecutive hourly intervals, each 0 mm, `(2026-10-27T00:00Z, 2026-10-28T00:00Z]`; station B, valid source flags with provisional quality. No duplicate/missing interval. |

F1 references A1, W0, W1, R1: `394 − 404 = −10 cm`, `394 − 402 = −8 cm`, elapsed 24 h, latest age 30 min. F2 references A2 and P1: sum 0 mm, 24 complete hours, window-end age 10.5 h. Both meet the proposed freshness policy. Retrieval/build times play no role in those calculations. The [screen copy](environmental-experience.md#complete-bilingual-example) is generated from these facts and no others.

| Case | Expected result / English example | German example |
| --- | --- | --- |
| Genuine zero P1 | “No rain recorded: 0 mm” with complete window and station | „Kein Niederschlag gemessen: 0 mm“ mit Zeitraum und Messstelle |
| P1 with one missing increment | No rainfall total/finding; “Incomplete rainfall window: 23 of 24 hours” | „Unvollständiger Niederschlagszeitraum: 23 von 24 Stunden“ |
| W1 absent | No level or zero substitute; “No verified measurement for this place” | „Keine bestätigte Messung für diesen Ort verfügbar“ |
| W1 aged beyond 2 h, cache rebuilt now | Remove low/current headline; “Last observed: 394 cm at [time]; outdated” in detail | „Zuletzt gemessen: 394 cm am [Zeitpunkt]; veraltet“ |
| W0/W1 provisional | F1 may display with “Provisional”; neither becomes validated on import | „Vorläufig“ bleibt sichtbar |
| W0 datum differs or is undocumented | Suppress delta; show only independently supported reading/reference | „Vergleich wegen unterschiedlichem oder unbekanntem Höhenbezug nicht verfügbar“ |
| W1 revised to 396 cm | New evidence revision: reference delta −8 cm and time delta −6 cm; invalidate old F1 | „Korrigierter Messwert“; neue Belegversion |
| Zero gauge / negative gauge | Retain 0 or negative cm if valid; no truthiness-based missing check | „0 cm“ bzw. negativer Pegelstand mit Höhenbezug |
| Model fixture M1 | SMI 0.15, topsoil 0–25 cm, example model v2/cell C, product date 2026-10-28, 14-day window 15–28 Oct, reference 1974–2023, verified example centroid-cell link only: “Modelled topsoil moisture: SMI 0.15, product dated 28 Oct 2026”; no category until method verified | „Modellierte Oberbodenfeuchte: SMI 0,15, Produkt vom 28.10.2026“; keine Grundwasseraussage |
| Bathing fixture B1 | Example site C, season 2025, official class good, release 1 and 2022–2025 assessment basis: “2025 bathing-water classification: good”; current restriction unknown | „Badegewässereinstufung 2025: gut“; aktuelle Einschränkungen unbekannt |
| Exceedance fixture D1 | Example reporting area D, year 2024, example parameter P, defined same-scope counts 2 of 100: “2 reported exceedances among 100 analyses in 2024”; no current compliance claim | „2 gemeldete Überschreitungen bei 100 Analysen im Jahr 2024“ |
| No D1 row | “No matching report in this release”; never “compliant” or 0 exceedances | „Kein passender Bericht in dieser Version“ |
| Two uncertain area matches | No city-level finding; “Choose a reporting area; supply match unconfirmed” | „Berichtsgebiet auswählen; Zuordnung zur Versorgung unbestätigt“ |
| Censored concentration `<0.01 mg/L` | Retain operator/limit, no zero conversion or threshold claim | „Unter der Berichtsgrenze von 0,01 mg/L“ |
| Air failed, water valid | Water finding survives; air notice records last successful evidence time | „Luftdaten konnten nicht aktualisiert werden“ |
| Forecast fixture (not selected) | Must show issue and valid times and forecast label; cannot feed `gauge.reading` | „Vorhersage“ mit Ausgabe- und Gültigkeitszeit |

Acceptance is a document-level traceability review in this checkpoint. Automated contract, normalization, correction and cache tests belong to checkpoint 3 and the source slices, using recorded real source fixtures separately from these invented examples.
