# Development scope

Droplet 0.2.0 is deployed on Jarvis. The architecture transition and initial source backfills are complete. This page describes the available app and work that can be evaluated next.

## Available now

Users can search German places, inspect nearby water/weather/air readings, open station sources and explore history on Trends. Email sign-in enables saved/default places and permitted profile edits. The interface supports English/German and light/dark themes.

The backend stores observations and revisions, tracks coverage, schedules source updates and computes evidence-based comparisons. Read [architecture](architecture.md), [user flows](user-flows.md) and [assessment rules](condition-assessments.md) for details. [Jarvis operations](../deploy/jarvis/operations.md) describes the running services.

## Work to evaluate separately

- Longer compatible history where supported, with explicit coverage and station metadata.
- Performance of national imports and repeated historical assessment queries under measured load.
- Further reduction of compatibility code after checking schema initialization, upgrade and restore dependencies.
- EEA reports, drinking-water reports and drought models after reviewing source rights, schemas and place matching.

Forecasts, a combined environmental score, professional entitlements and billing are not implemented.

## Change workflow

```mermaid
flowchart LR
    Inspect[Inspect current code and Git changes] --> Change[Make a focused change]
    Change --> Verify[Run relevant checks]
    Verify --> Document[Update affected documentation]
    Document --> Commit[Make a logical commit]
```

`main` contains the released architecture; `droplet-v2` has been merged. Use focused branches for new development and preserve unrelated changes. Commit subjects use forms such as `add(frontend): create trends route` or `fix(backend): adjust source refresh schedule`.

Use [testing](testing.md) for verification, [local development](local-development.md) for local services and [deployment](../deploy/jarvis/README.md) for production updates.
