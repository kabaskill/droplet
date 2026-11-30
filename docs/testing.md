# Testing

Run the checks that match the change. Documentation edits need link, command and diagram checks, not an application test run.

## Frontend

From `frontend/`:

```sh
bun run typecheck
bun run lint
bun run test:i18n
bun run test:history
bun run test:theme
bun run test:auth
bun run build
```

The localization tests check message/parameter parity, preferences and formatting. The history tests check full calendar ranges, missing versus zero rainfall and UTC day boundaries. These scripts use Node's native TypeScript execution; use a compatible Node version.

The auth tests check runtime configuration and invalid/unavailable responses.

The theme tests check text and button contrast for every measurement in both modes, distinguish metric colours, and verify mixed-station map colouring.

For UI work, check light/dark modes, English/German, keyboard focus and narrow screens. Verify map selection, source inspection, trends navigation, station/pollutant selection, saved-place actions and scrolling. Automated accessibility checks supplement, rather than replace, that review.

## Backend

From the repository root with backend dependencies installed:

```sh
.venv/bin/python -m unittest discover -s backend/tests
```

The suite includes parser/adapter, assessment, public-access, saved-place and compatibility tests. Some tests use SQLite; spatial queries and normalized-store integration require PostgreSQL/PostGIS. Tests marked with the integration environment requirement are skipped when it is absent.

## PostgreSQL integration

Use a disposable, separate database. The normalized-store tests require a name ending in `_test`, `_empty`, `_upgrade` or `_restore`. Never point them at the app database.

1. Create the test database with the required extension permissions.
2. Set `DROPLET_TEST_DATABASE_URL` to its private connection URL.
3. Apply migrations to that database and run the tests:

```sh
DATABASE_URL="$DROPLET_TEST_DATABASE_URL" .venv/bin/alembic upgrade head
.venv/bin/python -m unittest backend.tests.test_platform_postgres
```

These tests exercise real queries, idempotent writes, revisions, complete rainfall totals, cache invalidation, failed/resumed windows and assessment responses. The test fixtures use transactions and rollback; database creation and cleanup remain the operator's responsibility.

## Schema and recovery checks

```mermaid
flowchart LR
    Backup[Back up application data] --> Clone[Restore into a separate database]
    Clone --> Migrate[Apply Alembic]
    Migrate --> Check[Check counts and representative records]
    Check --> Verify[Run API and account checks]
    Verify --> Decide[Decide whether to release]
```

For future schema changes, verify both an empty installation and an upgrade from a representative dump. Compare saved/default places, observation history and source metadata. Verify a later sync advances coverage. Preserve a backup of new writes before any rollback.

Older geographic verification scripts use their own `CHECKPOINT_RESTORE_DATABASE_URL` guard and local BKG inputs. Read the script before running it; it is not the same fixture setup as the normalized-store suite.

Deployment is separate from testing. See the [deployment guide](../deploy/jarvis/README.md).
