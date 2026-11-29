# Water, weather and air measurements

Droplet keeps different metrics and averaging windows separate. A unit alone is not enough to establish that two values are comparable.

```mermaid
flowchart LR
    PEGEL[PEGELONLINE] --> Level[Gauge height in cm]
    PEGEL --> Flow[Discharge in cubic metres per second]
    DWD[DWD] --> Rain[Hourly rainfall in mm]
    Rain --> Rolling[Complete rolling 24-hour total]
    DWD --> Temperature[Air temperature at 2 m in degrees Celsius]
    UBA[UBA] --> Pollutants[Hourly PM2.5, PM10, NO2 and O3]
    UBA --> Category[Source air-quality category]
```

## River level and flow

Gauge height is relative to the station's local gauge zero. It is not water depth. Zero and negative gauge heights can be valid. Compare heights only within a compatible station/datum series. A changing datum must not appear as an environmental change.

Discharge describes how much water passes the gauge per second. It is a separate series with its own timestamp and availability. Missing discharge does not invalidate a gauge-height reading.

The importer retains gauge reference metadata and source low/normal/high flags where available. These flags are not Droplet forecasts, navigation permissions or general safety judgements.

## Rainfall

The importer keeps hourly increments and derives rolling 24-hour totals only from complete compatible windows. Zero means a measured dry interval. Missing or conflicting hours do not become zero.

For daily history from hourly rainfall, `/trends` sums a UTC day only when all 24 distinct one-hour intervals are present and aligned. Otherwise `total` is null. Rolling 24-hour totals overlap and must never be added together. Their daily minima/maxima describe the rolling series, not a daily rainfall sum.

## Temperature

Temperature is the source reading at two metres. The adapter preserves source quality and historical station-location metadata. It does not calculate a daily mean or replace gaps with estimates. The chart shows daily extrema of available readings; partial days can have fewer samples.

## Air quality

Pollutant observations use hourly windows and source-compatible concentration units. UBA's official category is separate from a single pollutant's comparison. Missing pollutants keep incomplete coverage visible. A roadside station can describe local traffic conditions rather than the surrounding city.

The Trends pollutant selector controls both the assessment and history query. The official category remains labelled separately.

## Freshness

River level/flow stay current for up to two hours, air for three hours and weather for 36 hours. These are Droplet age policies, not provider publication promises. Age is measured from the observation or window end. The system tolerates at most five minutes of future clock difference.

See [assessment rules](condition-assessments.md), [evidence rules](environmental-evidence-contract.md) and [sources](environmental-source-register.md).
