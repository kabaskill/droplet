# Development scope

This page replaces the old checkpoint execution plan. It describes the current local implementation and open work, not an instruction to deploy or a promise of future features.

## Available now

Users can search German places, inspect nearby water/weather/air readings, open station sources and explore history on Trends. Accounts can save places, choose a default and edit permitted profile fields. The interface supports English/German and light/dark themes.

The backend stores observations and revisions, tracks import coverage, schedules source updates and computes evidence-based comparisons. Read [architecture](architecture.md), [user flows](user-flows.md) and [assessment rules](condition-assessments.md) for details.

## Work to evaluate separately

- Longer compatible history where supported, with explicit coverage and station metadata.
- Performance of national imports and repeated historical assessment queries under measured load.
- Further reduction of migration-only code after restore compatibility is established.
- EEA reports, drinking-water reports and drought models only after source rights, schemas and place matching are reviewed.
- Production migration using the deployment runbook and verified backups.

There is no active implementation of forecasts, a combined environmental score, professional entitlements or billing. Earlier plans for those must not be read as existing capabilities.

## Change workflow

```mermaid
flowchart LR
    Inspect[Inspect current code and Git changes] --> Change[Make a focused change]
    Change --> Verify[Run relevant checks]
    Verify --> Document[Update affected documentation]
    Document --> Commit[Make a logical local commit]
```

Current work stays on `droplet-v2`; do not switch to or modify `main` as part of that work. Preserve unrelated changes. Commit subjects use forms such as `add(frontend): create trends route` or `fix(backend): adjust source refresh schedule`.

A local commit is not a deployment. Pushing, publishing and production changes need their own task scope. Use [testing](testing.md) for verification and [local development](local-development.md) for service commands.
