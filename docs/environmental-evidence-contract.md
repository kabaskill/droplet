# Evidence rules

Every displayed measurement should answer: what was measured, where, when, by whom and with which limitations? These rules describe the current normalized store and API, not a proposal for future sources.

## Observation fields

- **Identity:** row ID, station ID, metric ID, resolution, interval start/end and revision.
- **Value:** finite number and canonical unit. Zero and negative values remain valid where the metric permits them.
- **Quality:** `unknown`, `provisional`, `validated` or `withdrawn`. Revision is separate from quality.
- **Provenance:** source URL, ingestion time, content hash, source flags and metadata. Original units/values and provider revision are nullable when unavailable.
- **Context:** gauge datum, station-location configuration, averaging interval or archive hash where supplied by the adapter.

```mermaid
flowchart LR
    Source[Source record] --> Parse[Check units, time and flags]
    Parse --> Current[Current observation and revision]
    Current --> History[Historical query]
    Current --> Finding[Structured assessment]
    Finding --> References[Observation IDs and revision numbers]
    Finding --> Copy[English or German UI text]
```

## Time and missing data

Observation time is different from import time, provider-check time and response-build time. A recent import does not make an old observation current. API timestamps carry a timezone; stored instants use UTC. UBA source timestamps use fixed CET before conversion. Display dates use the browser timezone.

The database requires a null observation value to have quality `withdrawn`, and a withdrawn row to have a null value. Not receiving a row is not proof of a withdrawal: the adapter must establish that meaning. A failed import window is recorded independently. No missing reading becomes zero.

The discovery projection selects the latest non-null readings. The assessment endpoint instead considers the latest record including a withdrawal, and suppresses current findings when that record is unusable. Historical API results can include withdrawals.

## Comparison rules

Compare only the same station, metric, resolution and interval duration with compatible location metadata. Gauge-height comparisons also require a known, matching gauge datum. Unknown or changed metadata can remove a comparison while leaving the original reading visible.

Do not combine hourly rainfall increments with overlapping rolling totals. Do not compare an instantaneous temperature with a daily mean. Do not infer a complete air assessment from one available pollutant. Annual reports, model estimates and forecasts are not implemented observation products and must not be presented as current measurements.

## Revisions and traceability

Imports retain earlier row snapshots when observations change. Findings include the evidence IDs and revision numbers used. They are recomputed from current rows rather than persisted as translated prose. A consumer that needs to reproduce a previous result must retain its response and evidence references; the public observations endpoint exposes current rows, not an archive-revision endpoint.

Full downloaded source files are temporary in the current adapters. Hashes and selected metadata support tracing, but Droplet does not promise permanent storage of every raw provider payload.

Implementation: [schema](../backend/migrations/versions/0002_observation_platform.py), [writes](../backend/platform/storage.py), [assessments](../backend/platform/assessments.py).
