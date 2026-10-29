# Checkpoint 1 — decisions and local verification

Date: 28 October 2026. Scope: [implementation plan](implementation-plan.md), checkpoint 1 only. The user's instruction to follow the plan authorizes execution and the required local stopping commit. It does not resolve choices that the plan reserves for review.

Status: proposal delivered for review; **stop before checkpoint 2**. No interface, schema, source-ingestion or access-control changes are included. Nothing was deployed, pushed or published. No Jarvis access or changes to `deploy/jarvis/**` occurred.

## Review artifacts

- [Experience](environmental-experience.md): EN/DE desktop/mobile overview, topic detail and professional investigation, first-view budget, ordering and additive access matrix.
- [Evidence contract](environmental-evidence-contract.md): source-family records, place relationships, deterministic findings and edge-case traceability.
- [Source register](environmental-source-register.md): bounded products, rights, routes, publication/history semantics and unresolved evidence.

These are reviewable proposals. Producing the requested checkpoint is not recorded as user approval of every proposed choice.

## Decision log

All entries recorded 28 October 2026. Source versions/references are in the register; baseline behavior is grounded in commit `8818801a` and the current tree at `2802bde3`.

| ID | Decision or proposal; reason | Status / next dependency |
| --- | --- | --- |
| D1 | Work on local `main`, preserve measured-data baseline/accounts/history, use Podman, no deployment/push/PR/Jarvis work | Required by approved execution instructions; followed |
| D2 | Map source and renderer remain unselected; retain current map until checkpoint 5 | User research required at checkpoint 5; Natural Earth is not a fallback choice |
| D3 | Additive tier matrix: existing signed-in water/rainfall histories stay available; sources/dates/evidence methods and supported restrictions public | Proposed for checkpoint-1 review; baseline API limits checked; implement capability enforcement in checkpoint 7 |
| D4 | Professional assignment: recommend free self-service opt-in; administrator-assigned pilot is an alternative | User choice unresolved before checkpoint 7; no implicit promotion or revocation |
| D5 | Initial subsets: PEGELONLINE W/Q/references; DWD precipitation + temperature; UBA four pollutants/official assessment; EEA bathing classes + German river nitrate samples; reported drinking-water exceedances; conditional UFZ SMI | Proposed for review; resource schemas/coverage must be verified within respective source checkpoints. Forecast/navigation/warning products not selected |
| D6 | Product-specific polling/freshness; retain baseline 2 h gauge / 36 h rain and 395-day measured retention initially | Proposed policies in register; checkpoint 3 must settle new source thresholds, raw-artifact retention, correction rechecks, storage budgets and export/query caps without erasing valid history |
| D7 | Common provenance envelope with typed source-family payloads and independent place associations | Proposed contract; actual additive schema chosen in checkpoint 3 after review; no generic metric-store rewrite approved |
| D8 | At most three first-view slots, selected topic first; explicit dated model/report context; no mixed environmental score | Proposed experience; sample arithmetic/traceability reviewed below |
| D9 | Drinking-water reuse, portable source route, field semantics and geographic joins unresolved | Dependency for 6c; sample inspection is not publication permission or full coverage validation |
| D10 | UFZ numerical product reuse remains unresolved despite discoverable NetCDF links | Dependency for 6d; obtain rights or seek an explicit deferral at that stop |
| D11 | EEA German nitrate/site coverage and UBA current endpoint/averaging schema still need sample audit | Dependencies for 6b/6a respectively; no unsupported nationwide/history promises |
| D12 | UI language selection and formatting use EN/DE; timezone independent; browser-local language preference initially | Proposal for checkpoint 2; account-synced preference is undecided and unnecessary for initial localization |

Checkpoint 3 follow-up: D6 policies and D7 additive storage are implemented/documented in [the foundation](environment-foundation.md). Future source thresholds are starting policies subject to their sample validation; map/professional/access/rights gates remain unchanged.

## Preflight evidence

`git status --short` was empty before work. Branch was `main`; `git merge-base --is-ancestor 8818801a HEAD` succeeded. Recent history started with `2802bde3` (revised plan), `8818801a` (measured-water baseline), and `fdd46adc` (earlier planning). Read the completed [baseline verification](baseline-verification-2026-10-28.md); no remote audit was repeated. No applicable `AGENTS.md` was found in the repository or parent chain.

Reviewed active frontend routes, WaterApp/WaterHistory, query keys/refetch behavior, API auth/history limits, saved places, models/migrations, normalization, persistence, gauge catalogue and worker schedule. The baseline's source/date display and usable history remain the compatibility floor. Legacy modules/tests still exist; their presence does not reactivate retired routes.

Local topology inspection covered root `docker-compose.yml`, backend/frontend Dockerfiles, dependency files and example environment definitions. Existing Compose declares frontend/backend/worker/scheduler plus PostgreSQL 16, Redis 7 and Keycloak 26.2; its published ports are not loopback-bound, its sample development credentials are checked in, and Keycloak has no dedicated persistent volume in that file. Do not launch it unchanged for the next implementation checkpoint. Prepare an isolated local configuration with loopback-only ports, dedicated project volumes (including identity data if persisted), an ignored/private environment file, and development-only credentials. Do not reuse a production connection or reset existing volumes.

Verified Podman 5.8.9 on this host. `podman system connection list` contained no remote connections; local info reports `/run/user/1000/podman/podman.sock` and local storage. `podman --remote=false ps` showed no running containers. `podman compose version` selected `/usr/libexec/docker/cli-plugins/docker-compose` v5.6.1 as its external provider. This is the Compose client invoked by Podman, not a Docker daemon. No standalone `podman-compose` was available or required for configuration validation.

Sandboxed Podman inspection initially failed because it could not create `/run/user/1000/libpod`; approved local execution succeeded. No container/volume was started, removed or pruned. The PostgreSQL/Redis/Keycloak stack and full authenticated browser journeys remain **unverified**, not passed. Checkpoint 1 is documentary; prepare and verify isolated startup/stop commands before application work in checkpoint 2, and migration/backup/restore operations before checkpoint 3. Do not call a Compose config check a running-stack check.

## Commands and results

Run from the repository root unless stated otherwise. These commands were actually executed; future runtime commands are intentionally not labelled verified.

```sh
git status --short
git branch --show-current
git merge-base --is-ancestor 8818801a HEAD
podman system connection list
podman info --format '{{.Host.RemoteSocket.Path}} {{.Store.GraphRoot}}'
podman --remote=false ps --format '{{.Names}} {{.Ports}}'
podman --version
podman compose version
podman compose -p droplet-checkpoint-local --env-file /dev/null config --services
```

Result: clean baseline/main/ancestry confirmed; local runtime information and seven-service Compose parsing succeeded. The project name and empty env file isolate configuration evaluation from local secrets; no services were started by these commands.

```sh
# In frontend/; use installed executables, avoiding launcher resolution.
node node_modules/typescript/bin/tsc -b --pretty false
node node_modules/eslint/bin/eslint.js .
```

Result: both passed. `tsc -b` checks the referenced app/node projects; no code changes required.

Initial `python3 -m unittest discover -s backend/tests -v` on host Python 3.14 failed to import two modules because Flask was absent; five tests ran successfully. An isolated dependency-install attempt inside the network sandbox failed DNS resolution. These were environment prerequisites, not product regressions.

The following isolated setup used Python 3.12, matching the backend Dockerfile's major/minor version, with download permission and all installs/cache under `/tmp`:

```sh
UV_CACHE_DIR=/tmp/droplet-checkpoint-uv-cache \
UV_PYTHON_INSTALL_DIR=/tmp/droplet-checkpoint-python \
uv venv --python 3.12 /tmp/droplet-checkpoint-1-py312
UV_CACHE_DIR=/tmp/droplet-checkpoint-uv-cache \
uv pip install --python /tmp/droplet-checkpoint-1-py312/bin/python \
  -r backend/requirements.txt
/tmp/droplet-checkpoint-1-py312/bin/python -m unittest discover -s backend/tests -v
```

Result: **42 tests passed**, Python 3.12.15. The source-failure messages in the suite are expected fixture cases. Tests use in-memory SQLite and mocked sources/auth where defined; they do not verify PostgreSQL locking, Redis availability or a live Keycloak session. Requirements pin direct dependencies but not every transitive dependency; this is not a new lockfile guarantee.

Document validation: checked relative links and local heading anchors in the four new documents and the changed plan/README introduction; checked `git diff --check`; reviewed F1/F2 arithmetic and acceptance cases; inspected the scoped staged diff before the stopping commit. No browser or source-ingestion acceptance is claimed for these text-only proposals. Historical README content and its pre-existing missing interview-notes link remain for checkpoint 8's wider reconciliation.

## Acceptance review and handoff

| Checkpoint-1 acceptance | Evidence |
| --- | --- |
| Desktop/mobile, English/German, overview/detail/professional examples | Experience wireframes, bilingual copy and two-record investigation example |
| Substantive findings, small information budget | Two sample findings, maximum three slots, eligibility-before-ranking and explicit fallbacks |
| Traceable assertions | F1 → A1/W0/W1/R1, F2 → A2/P1; exact source/datum/window and arithmetic in contract |
| Zero/missing/stale/provisional/model/annual/uncertain matching | Contract acceptance table; no invented certainty or combined score |
| Three free tiers without silent loss of current history | Matrix grounded in existing API/UI range checks; account/place alias transition explicit |
| Six source records and open choices | Source register S1–S6 and decisions D2–D12 |

No new schema or migration is shipped, so rollback is a reversal of the documentation commit only; no database recovery action is needed for this checkpoint. Before database work, record and test isolated backup/restore and migration/rollback commands against representative local data. Never substitute deletion of volumes for recovery.

The stopping commit's hash is reported in the chat handoff (embedding a commit's own hash in its contents is not possible). Resume only when the user instructs continuation, taking their review into account. Next: checkpoint 2, localization of the existing interface; the broader interface rebuild belongs to checkpoint 4 and the map decision to checkpoint 5.
