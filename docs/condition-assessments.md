# Station condition assessments

Droplet interprets stored observations through `/api/v1/assessments?station=…&metric=…&resolution=…`. The endpoint is public, database-only, and has a generated TypeScript contract. It returns structured findings, observation IDs and revisions, an interpretation version, evaluation time and expiry. English and German prose belongs to the frontend catalogue.

The overview displays a short finding beside each selected station. The public `/trends` route offers a full-width view for the selected city, topic and station, with a pollutant selector for air. Topic and individual-station details explain the change, historical context, evidence quality and method. Air comparisons identify the selected pollutant; the existing provider air-quality category remains separate. River levels may also show the provider's reported low/normal/high state. Higher and lower are descriptive, with no combined environmental score or general better/worse label.

## Interpretation version `station-assessments/2`

- **Eligibility:** The latest source record, including withdrawals, governs the assessment. Future observations beyond five minutes and readings older than two hours (river), three hours (air) or 36 hours (weather) cannot produce current findings. A usable provisional observation retains its quality. Missing and withdrawn values never become zero. Expiry is at most ten minutes and earlier at the freshness boundary. The frontend refreshes every minute and removes expired headlines even if a refresh fails.
- **Comparability:** Same station, metric, resolution and interval duration; matching station-location metadata. Gauge heights additionally require a known matching gauge datum. Unknown or changed datums prevent height differences and rankings. A station association never establishes city-wide conditions.
- **Recent change:** Independently compare with the nearest compatible observations to 24 hours and 168 hours before the current reading, within one hour either side. Ties choose the earlier timestamp. Report the actual elapsed hours and absolute difference in the metric's unit. A missing daily comparison does not suppress an available weekly comparison. Only an exact zero is labelled unchanged; this is a point-to-point comparison, not a fitted trend or forecast. A rainfall comparison concerns two separate rainfall windows; rolling totals are never summed.
- **Seasonal context:** Compare the same calendar month in the previous ten complete calendar years, at the same UTC time of day within one hour. Choose one observation per UTC day, nearest to the current time of day, so sampling frequency cannot dominate. Each reference year needs at least 80% of the month's days, and at least five eligible years are required. The typical range is the inclusive 10th–90th percentile, with a median and explicit reference years. These are Droplet descriptive rules, not official alert thresholds or a climatological normal.
- **Available record:** The historical query begins on 1 January ten years before the current observation's year. Compare the selected daily observations over that bounded interval only. Require a span of at least 730 days and at least 80% daily coverage across the actual span. Only a strict new extreme qualifies. Copy specifies comparable daily readings and the actual dates; it never claims an all-time record.
- **Corrections:** Assessments read current observation revisions on every request. Supporting revision IDs change after corrections. No separate persisted assessment or Redis cache can retain an obsolete finding.

Five reference years and 80% coverage are conservative initial product rules, not a guarantee against all sampling bias. Their version makes future changes reviewable and reproducible. Baseline observations and current observations must describe the same statistic; an instantaneous temperature is never compared with a daily mean.

## Local history audit, 27 November 2026

The normalized store contained river observations from 22 October 2026 and weather/air observations from late November 2025. These are national earliest dates, not promises of complete history at every station. The current import cannot support five reference years or two-year record findings. Recent-change statements, provider classifications and explicit limited-history messages are the supported initial experience. Longer history can enable comparisons automatically once the evidence requirements are met.

## Validation

Pure rule tests cover zero, signed readings, freshness boundaries, missing/withdrawn values, station/datum changes, baseline selection, duplicate sampling, coverage gates, seasonal context, record scope and revisions. PostGIS API tests verify serialization, correction and withdrawal against migrated disposable databases.

## Trend presentation

The detail page leads with the assessment, followed by the station's latest reading and historical evidence. The daily chart covers all 7, 30, 90 or 365 selected UTC calendar days, including leading, internal and trailing gaps. Each bar shows daily extrema, or a complete daily rainfall total when hourly rainfall is selected. Incomplete rainfall days remain gaps. Tables remain available to keyboard and screen-reader users and show station-configuration changes. Charts do not combine incompatible configurations.

When seasonal evidence is sufficient, a separate reference graphic compares the current reading with the typical range and median. That comparison describes individual observations; it is not overlaid on daily-extrema bars, which describe a different statistic. Record context is presented separately from seasonal condition and recent changes.
