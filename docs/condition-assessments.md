# Condition assessments

Assessments explain the latest usable reading at one station. The API returns structured comparisons and evidence references; the frontend supplies English or German sentences. The current rule version is `station-assessments/2`.

```mermaid
flowchart TD
    Latest[Latest record] --> Usable{Usable and current?}
    Usable -->|No| Notice[Missing, withdrawn, future or stale notice]
    Usable -->|Yes| Condition[Available source condition]
    Condition --> Daily[Independent daily comparison]
    Condition --> Weekly[Independent weekly comparison]
    Condition --> History{Enough compatible history?}
    History -->|Yes| Context[Seasonal range and eligible record context]
    History -->|No| Limited[Limited historical context]
```

## Current eligibility

The latest record, including a withdrawal, governs eligibility. A missing/withdrawn value produces no current finding. A reading more than five minutes in the future is unusable. Age limits are two hours for rivers, three for air and 36 for weather. Equality at the age limit remains current.

Responses expire after at most ten minutes, or just after the freshness boundary. The frontend polls every minute and removes expired headlines even when refresh fails. Provisional readings remain provisional.

## Daily and weekly change

Compare independently with observations approximately 24 and 168 hours earlier. Each comparison accepts a compatible reading within one hour of its target; nearest wins, with ties choosing the earlier timestamp. Return the actual elapsed hours and signed difference in the metric's unit. Only an exact zero is unchanged.

These are point-to-point changes, not a fitted trend or a forecast. A missing daily comparison does not hide an available weekly one. Rainfall comparisons compare separate windows, never sums of overlapping totals.

## Seasonal context

Use the same calendar month in the previous ten complete calendar years and the same UTC time of day within one hour. Choose one reading per UTC day, nearest to the current time of day, so frequent sampling does not dominate.

Each included year needs at least 80% of that month's days. At least five eligible years are required. The 10th–90th percentile is the typical range, with boundaries included. Return the median, sample count and explicit reference years.

The range is a Droplet descriptive rule, not an official warning threshold or a climatological normal. A separate graphic compares the current reading with this distribution; it is not overlaid on daily extrema, which describe a different statistic.

## Available-record context

The historical query starts on 1 January ten years before the current reading's year. Among selected comparable daily readings, require at least 730 days of span and 80% daily coverage across the actual span. Only a strict new minimum or maximum qualifies.

The UI names the actual period and the comparable daily scope. It never claims an all-time record. Records, seasonal condition and recent direction remain separate: low water can be rising.

## Comparability and limits

Use the same station, metric, resolution, interval duration and compatible station-location metadata. Gauge heights also require a known matching datum. Higher or lower does not automatically mean better or worse. Air comparisons describe the selected pollutant; the official source category remains separate.

The 27 November 2026 local audit found roughly five weeks of river history and one year of weather/air history. That dated snapshot did not support seasonal or record claims. Check current coverage rather than treating it as a permanent count. The CLI's five-year backfill limit may also leave fewer than five complete reference months; requesting a backfill does not guarantee seasonal eligibility.

Implementation: [assessment engine](../backend/platform/assessments.py), [API contract](../backend/api/platform_routes.py), [UI](../frontend/src/components/app/ConditionAssessment.tsx). Tests cover freshness, zero, revisions, withdrawals, metadata changes, coverage and sampling frequency.
