# Checkpoint 2 — implementation and local verification

Dates: 28–29 October 2026. Scope: [implementation plan](implementation-plan.md), checkpoint 2. The user explicitly authorized continuation from checkpoint 1, and later asked to finish checkpoint 2 after a usage interruption.

Status: **implemented and locally verified; stop before checkpoint 3**. The stopping commit hash is supplied in the chat handoff. Work remains on local `main`; nothing was pushed, published or deployed. No Jarvis access or changes to `deploy/jarvis/**` occurred.

## Delivered

- Shared typed English/German message catalogues and formatters, visible persisted language choice, browser-language selection, English fallback and document language metadata.
- Localized active measured-water navigation, map names/tooltips/controls, readings/source explanations, history charts/tables, account flows, owned authentication/error screens and accessibility labels. German search matches translated state names while preserving original proper names.
- Locale-aware numbers, units, absolute/relative times and plural messages; display timezone remains independent of UI language. Zero measurements remain zero.
- Stable additive API validation codes and client-localized errors, without changing canonical measurements or timestamps.
- Keycloak locale handoff and English/German support in the local fresh-realm import.
- Isolated loopback-only Podman infrastructure, persistent development volumes and [verified local commands](local-development.md), closing checkpoint 1's running-stack preflight gap.

See [localization](localization.md) for the extension rules and owned/provider text boundary. Subsequent checkpoints must add both languages for new UI messages.

## Evidence

| Check | Result |
| --- | --- |
| Backend unit/API suite, Python 3.12.15 and 3.12.16 | 44 tests passed; includes canonical English/German API values and four stable validation codes |
| Frontend localization tests, Node 26.13.0 | 8 passed; catalogue/parameter parity, preference/fallback, zero/sign/units, dates/timezone, relative time/plurals, stale/missing evidence and proper names |
| ESLint, TypeScript project build, Vite production build | Passed; module-register deprecation and >500 kB bundle warnings remain |
| Desktop browser | English/German selection, reload persistence, actual gauge/rain readings, source details, chart/table labels, same Europe/Berlin timezone under both languages |
| Mobile browser | German layout at 390×844 and 320×740, no horizontal document overflow; navigation, language controls, chart range and reading details remain usable |
| Accessibility/keyboard | Localized document language, selector/navigation/map/chart/close labels inspected in accessibility tree; keyboard map marker selection and mobile menu dismissal checked |
| Authentication | Local test account sign-in/sign-out, English and German provider login pages receiving `ui_locales`, own login and account controls, saved/default Bavaria place and authenticated 7-day history |
| Failure and recovery | Stopped local API produced translated load/retry messages; language switching changed the existing error. API restart restored measured data |
| Local stack | PostgreSQL/Redis/Keycloak started through Podman, no remote connection; Redis PONG; stop/start retained 15 water + 16 rainfall observations, saved/default place and migration versions 001/002 |

After the usage interruption on 29 October, the stopped containers and host preview were restarted. The temporary Python environment was recreated from the same requirements with Python 3.12.16; all 44 tests passed again. Retained observations and the saved/default place were confirmed. The browser correctly marked the older water readings as stale, and mobile menu dismissal and keyboard marker selection were verified.

The browser used real observations from one deliberate invocation of the existing refresh task, not fabricated samples. No source expansion, new scheduler, schema, cache foundation or access-tier change was launched. The test identity is local-only and contains no real personal information.

## Limits and next stop

Provider registration, reset emails and account-console translations were not exhaustively exercised; no remote realm was updated. The existing full-reload sign-in behavior is documented separately from language persistence. Browser inspection is not a full assistive-technology audit. Automated backend tests primarily use SQLite/mocks; this checkpoint's live PostgreSQL/auth checks complement them but do not claim the outage/concurrency/restore coverage reserved for checkpoint 3.

No migration rollback is needed for this additive localization change. Reversing its code commit does not require deleting local accounts, observations or volumes. Backup/restore rehearsal remains checkpoint 3 work. The local preview and isolated infrastructure are left running for review; stop commands are documented.

Documentation links and whitespace were checked and the exact scoped staged diff reviewed before committing. Checkpoint 3 (backend normalization/caching foundation) has not started. The map choice and other decisions reserved for later checkpoints remain open.
