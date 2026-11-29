# Language and appearance

Droplet supports English and German. Language, display timezone and theme are separate choices.

```mermaid
flowchart TD
    Start[Open app] --> Saved{Valid saved language?}
    Saved -->|Yes| Preference[Use saved English or German]
    Saved -->|No| Browser{Supported browser language?}
    Browser -->|Yes| Match[Use first supported language]
    Browser -->|No| English[Use English]
    Preference --> Format[Format canonical API data]
    Match --> Format
    English --> Format
```

## Language

`droplet-language` in local storage keeps `en` or `de`. Regional browser languages match their base language. Unsupported saved values are ignored; storage failure still allows an in-memory choice. Changing language updates the document's `lang` attribute.

Complete messages live in `frontend/src/i18n/messages.ts`. German uses the same typed keys as English. Tests check interpolation-parameter parity. Missing messages fall back to English and then to the key for diagnosis. Add both languages when introducing UI text; do not store translated prose in API/domain records.

Source and station proper names stay original. State names use localized labels where known. API IDs, values, units and timestamps do not change with language.

## Formatting and time

`useI18n()` provides shared Intl number, date, relative-time, unit and plural helpers. Numeric readouts generally show at most one decimal and preserve zero/sign. Very small non-zero assessment changes use a less-than label rather than displaying a zero change.

The display timezone is the browser's resolved IANA timezone. Changing language does not change that zone or the underlying instant. Dates include a year and timestamps include a timezone. Daily trend buckets stay in UTC even when displayed observation timestamps use a local zone.

Relative ages update as the views render and refetch. Assessment expiry also has a timer; it does not wait for another successful import.

## Theme and layout

The app uses Geist and semantic CSS tokens. Green identifies general navigation. Dark mode uses brighter neutral charcoal surfaces rather than green-tinted backgrounds.

Measurement accents use shared CSS tokens: blue for river level, teal for river flow, indigo for rain, orange for temperature and violet for air. PM10, NO₂ and O₃ have separate accents when selected; PM2.5 uses violet. Labels and icons remain visible so colour is an additional cue. The same tokens drive readings, map topic controls and markers, assessments, and Trends charts. Stations offering several measurement types use a neutral marker in All; choosing a topic applies its colour. Air-quality category labels still come from the provider and are separate from measurement identity.

Light and dark surfaces are defined in `frontend/src/index.css`. The theme provider supports the system preference, a stored browser choice and a manual toggle. Press **D** outside editable controls to switch theme.

Keep focus indicators, error states and readable contrast in both themes. Keep explanatory text behind labelled disclosures when it is not needed for the first read. The map sidebar owns its vertical scrolling; station lists expand naturally. Daily tables may scroll horizontally on small screens but do not trap vertical page scrolling.

Keycloak owns its forms and account console. The theme shares Droplet styling, and login requests pass the selected language. Existing realms need supported locales configured separately.

Checks: [localization tests](../frontend/tests/i18n.test.ts), [theme provider](../frontend/src/components/theme-provider.tsx), [formatters](../frontend/src/i18n/core.ts).
