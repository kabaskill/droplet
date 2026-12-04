# Droplet documentation

Droplet shows environmental measurements near places in Germany. It explains recent changes, shows the station behind each reading, and provides history when records are available.

These pages describe the optimized runtime merged into `main` and deployed on Jarvis on 4 December 2026. The `legacy` branch preserves the previous release, including its original ingestion and identity code. The existing weather database and completed historical imports are retained.

## Start here

- [User flows](user-flows.md): search, readings, trends, saved places and account settings.
- [Local development](local-development.md): setup, ports, commands and troubleshooting.
- [Architecture](architecture.md): components, responsibilities and code layout.
- [System design](system-design.md): requests, ingestion, caching and failure handling.

## Reference

- [Configuration](configuration.md): local settings, runtime auth and Jarvis templates.
- [API](api.md): endpoints, examples and query limits.
- [Data model](environment-foundation.md): observations, revisions, geography and saved places.
- [Evidence rules](environmental-evidence-contract.md): time, quality, provenance and comparison rules.
- [Condition assessments](condition-assessments.md): daily, weekly, seasonal and record comparisons.
- [Water and weather](measured-water-weather.md): measurement meanings and aggregation.
- [Sources](environmental-source-register.md): enabled providers, attribution and coverage limits.
- [Map discovery](map-discovery.md): place search, station selection and map assets.
- [Sign-in](sign-in.md): Better Auth, sessions, private data and administration.
- [Scheduled ingestion](ingestion.md): timers, recent imports, backfills and resource limits.
- [Runtime validation](runtime-validation.md): measured checks on Jarvis.
- [Localization and appearance](localization.md): language, formatting and theme conventions.
- [Testing](testing.md): frontend, backend and database checks.
- [Architecture history and compatibility](architecture-assessment.md): the completed transition and retained upgrade helpers.
- [Development scope](implementation-plan.md): implemented features and open work.
- [Jarvis deployment](../deploy/jarvis/README.md): release images and application updates.
- [Jarvis operations](../deploy/jarvis/operations.md): service monitoring and completed backfills.

Relationships and flows use Mermaid diagrams. Lists describe individual settings and fields.

## Important limits

A nearby station is not a measurement of the whole city. Missing readings are not zero. Older readings remain dated history, not current conditions. Historical comparisons need enough compatible observations. Droplet does not provide forecasts, safety advice or one combined environmental score.
