# English and German localization

Checkpoint 2 local implementation, 28–29 October 2026. See the [verification record](checkpoint-2-record.md).

The active measured-water interface supports English and German, including navigation, search, conditions, measurements, chart/table descriptions, source explanations, account controls, owned login/error/not-found screens and accessible names. Source, gauge, river and weather-station proper names remain original. State names are localized, including the map before API data arrives. Retired index/AI components are not routed or reactivated by this work.

## Selection and formatting

The visible language selector is available in desktop navigation and the mobile toolbar, as well as standalone owned screens. `droplet-language` in browser local storage stores `en` or `de`. A valid saved choice wins; otherwise the first supported language in `navigator.languages` wins (including regional variants). English is the final default. An unsupported saved value is ignored. Storage failure leaves the in-memory choice usable. This preference is browser-local, not account-synced. The document's `lang` changes with the choice.

`frontend/src/i18n/messages.ts` contains complete messages with named parameters. German has the same typed keys as English; tests check parameter parity. Missing entries fall back to English, then the key itself for diagnosis. Add both translations whenever subsequent checkpoints introduce interface text; do not assemble translated sentence fragments.

`useI18n()` supplies shared `Intl.NumberFormat`, `DateTimeFormat`, `RelativeTimeFormat` and `PluralRules` helpers. Numbers retain zero/sign and use at most one displayed decimal, matching the measured interface. Units use Intl for prose; chart/readout symbols `cm` and `mm` are language-neutral. Dates include a year; timestamps include the zone. Relative timestamps supplement the absolute observation date. Invalid or missing dates display a translated unavailable message.

Display timezone is the browser's resolved IANA timezone, captured independently of language. It is named above selected-place readings; switching language does not change it or the underlying instant. There is no new timezone preference. Relative ages update when the component renders, including normal query refreshes; there is no separate ticking timer.

## API and authentication boundary

API values, units, timestamps, IDs and condition codes stay canonical and locale-independent. Validation responses now include stable `code` values (`unknown_region`, `recent_fixed_window`, `invalid_history_range`, `invalid_place_request`), retaining existing diagnostic `error` text for compatibility. The active client displays its own translated contextual error messages, not backend exception prose. Authentication state stores message keys so an error already visible also changes language.

Droplet owns the login landing page, account navigation and session/error messages. Keycloak owns credential entry, registration, password recovery, emails and its account console. Login requests pass the selected locale through the adapter's `locale` option (`ui_locales`); the external account URL carries `kc_locale`. The realm import enables English/German and defaults to English. Built-in Keycloak translations/theme determine provider text; these are not copies of Droplet's catalogue.

The isolated fresh realm's English and German login pages were verified. Registration, reset emails and provider account-console translations were not exhaustively exercised. Existing realms are not overwritten by startup import: enabling their supported locales is a separate operator action, outside this local checkpoint. No existing identity provider or remote realm was changed.

The existing Keycloak session initialization does not silently restore sign-in after every full application reload; selecting Sign in can reuse the provider's SSO session. Language persistence is independent of this existing behavior. No account capability or session-lifecycle redesign is included.

## Checks

Run `npm run test:i18n` in `frontend/` with the verified Node 26.13.0 runtime (the test uses native TypeScript execution), plus the project's lint/type/build checks. Tests cover catalogue/parameter parity, preference/default/fallback behavior, zero/sign/units, dates/timezone, relative time/plurals, condition evidence and proper-name preservation. The backend suite checks canonical API values under English/German headers and stable validation codes. See [local commands](local-development.md) for the complete workflow.
