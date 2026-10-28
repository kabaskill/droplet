# Environmental experience proposal — checkpoint 1

28 October 2026 · **Ready for user review; proposed behavior, not implemented UI.**

This is the review artifact for [checkpoint 1](implementation-plan.md). Read alongside the [evidence contract](environmental-evidence-contract.md), [source selections](environmental-source-register.md), and [decision/verification record](checkpoint-1-record.md). The earlier `prototypes/water-experience.html` remains a historical water-only sketch, not this proposal's specification.

## What the first screen should answer

“What has been observed near this place, when, and what is it being compared with?” Select a place, show one map topic, then at most three findings. Every finding opens its own evidence. All tiers start with the same compact overview; professional tools open deliberately.

Default selection order: an explicit URL place, the signed-in user's saved default, then no selection with a search/list prompt. Do not infer a city from IP or silently replace an unresolved saved place. Initially use River level as the map topic; preserve the user's selected topic while switching places. If it has no coverage, show that state and offer another topic without automatically switching the map.

## Desktop and mobile layout

These wireframes specify layout, not map geography or a renderer. Breakpoints are proposals to check with real content in checkpoint 4.

```text
Desktop, approximately 1280 × 800
┌─────────────────────────────────────────────────────────────────────┐
│ Droplet    Explore / My places          English | Deutsch    Account │
├───────────────────────────────────────┬─────────────────────────────┤
│ Search city or place                  │ Passau · Bavaria      ☆ Save│
│ Topic: River level ▾     List / Map    │ Individual nearby sources   │
│                                       │                             │
│ Map: one primary topic                │ 1  Gauge finding       Open │
│ City labels → individual markers      │    Station · time · source  │
│ on selection/zoom                     │ 2  Rainfall finding    Open │
│                                       │    Station · window · source│
│ Focus/tap marker → compact popover     │ 3  Only if eligible         │
│ Name · value · time · Open details     │                             │
│                                       │ Other topics ▾              │
│ Topic legend and attribution          │ Explore evidence →          │
└───────────────────────────────────────┴─────────────────────────────┘

Mobile, approximately 390 × 844 (also support 320 px wide)
┌────────────────────────────────┐
│ Menu   Droplet    EN / DE       │
│ Search city or place           │
│ Passau · Bavaria        ☆ Save │
│ Topic: River level ▾           │
│ List / Map                     │
│ Compact map or place list      │
│ Selected station and legend    │
├────────────────────────────────┤
│ 1 Gauge finding · Open         │
│   Station · time · source      │
│ 2 Rainfall finding · Open      │
│   Station · window · source    │
│ Other topics ▾                 │
│ Explore evidence →             │
└────────────────────────────────┘
```

On mobile, findings follow the map in normal page flow; there is no map gesture required to reach them. Detail opens as a page with Back, retaining place, topic, viewport and scroll state. On desktop it can replace the overview rail with a wider detail pane. The list/search alternative exposes the same findings. Tabs, topic choices and markers must be keyboard operable with visible focus; tap/focus opens the same popover, Escape dismisses it and restores focus. Source and date labels are text, not hover-only. German text wraps without clipping. Target touch controls are at least 44 × 44 CSS pixels. Color always has a text equivalent.

## Complete bilingual example

**All values, times, references, associations and station names below are invented design fixtures.** `example:*` IDs in the evidence contract keep them identifiable. Passau is a real city used only as a discovery label; these examples establish no actual source match or condition. Fixtures remain in documentation and must never enter ingestion, migrations, production fallbacks or seed data.

Example view time: 28 October 2026, 11:30 Europe/Berlin (10:30 UTC). The two eligible overview findings are F1 and F2 in the contract.

| Screen element | English | Deutsch |
| --- | --- | --- |
| Demo notice | Design example · invented data | Entwurfsbeispiel · erfundene Daten |
| Navigation | Explore · My places · Account | Entdecken · Meine Orte · Konto |
| Search and choice | Search city or place · River level · List / Map | Stadt oder Ort suchen · Wasserstand · Liste / Karte |
| Selected place | Passau · Bavaria · Individual nearby sources | Passau · Bayern · Einzelne Messstellen in der Umgebung |
| F1 headline | Below the gauge's MNW reference: 394 cm, down 8 cm over 24 hours. | Unter dem MNW-Referenzwert des Pegels: 394 cm, in 24 Stunden um 8 cm gefallen. |
| F1 context | Example gauge A · Example river · 28 Oct 2026, 11:00 CET · Provisional · PEGELONLINE (example) | Beispielpegel A · Beispielfluss · 28.10.2026, 11:00 MEZ · Vorläufig · PEGELONLINE (Beispiel) |
| F2 headline | No rain recorded: 0 mm over the complete 24-hour window. | Kein Niederschlag gemessen: 0 mm im vollständigen 24-Stunden-Zeitraum. |
| F2 context | Example weather station B · 27 Oct 01:00–28 Oct 01:00 CET · Provisional · DWD CDC (example) | Beispielwetterstation B · 27.10., 01:00–28.10.2026, 01:00 MEZ · Vorläufig · DWD CDC (Beispiel) |
| Topic navigation | Other topics · Air quality · Bathing water · Drinking-water reports · Soil moisture | Weitere Themen · Luftqualität · Badegewässer · Trinkwasserberichte · Bodenfeuchte |
| Detail action | Open evidence · Save place · Explore evidence | Belege öffnen · Ort speichern · Daten untersuchen |

The reference comparison means something specific at this gauge. It is neither a universal harm label nor evidence of navigation restrictions, river depth, tap-water supply, swimming safety, or causation by rainfall.

### River detail, opened from F1

| Content | English | Deutsch |
| --- | --- | --- |
| Heading | River level · Example gauge A | Wasserstand · Beispielpegel A |
| Value/reference | 394 cm above gauge zero. 10 cm below MNW, the published mean low-water reference of 404 cm for 2006–2015 (example period). | 394 cm über Pegelnullpunkt. 10 cm unter MNW, dem veröffentlichten mittleren Niedrigwasserstand von 404 cm für 2006–2015 (Beispielzeitraum). |
| Change | 402 → 394 cm, 27–28 Oct 2026 at 11:00 CET. Same gauge and datum; two observed endpoints. | 402 → 394 cm, 27.–28.10.2026 jeweils 11:00 MEZ. Gleicher Pegel und Höhenbezug; zwei gemessene Endpunkte. |
| Chart/table | Last 24 hours · View measurements · Gaps are not interpolated | Letzte 24 Stunden · Messwerte anzeigen · Lücken werden nicht interpoliert |
| Method | Gauge height is not river depth. This comparison describes this gauge only. | Pegelstand ist keine Wassertiefe. Der Vergleich gilt nur für diesen Pegel. |
| Provenance disclosure | Source · Observed · Retrieved · Quality · Reference period · Method version | Quelle · Gemessen · Abgerufen · Qualität · Referenzzeitraum · Methodenversion |

At the example view time of 11:30 CET, the recent-24-hour chart contains only W1: W0 at 11:00 the previous day is outside that range. W0 remains explicitly dated in the separate comparison above. Do not move the public history window or draw a curve to include it. A real chart offers its accessible data table, units and measurement times; no decorative curve supplies nonexistent observations. Recent 24-hour history stays public. Signed-in users retain existing longer periods.

### Professional exploration example

Open “Explore evidence / Daten untersuchen”, then choose series, range, resolution and export. Keep context visible: `Example gauge A / Beispielpegel A`, `27–28 October 2026 / 27.–28. Oktober 2026`, `Gauge level (cm) / Pegelstand (cm)`, `Observed points / Messpunkte`.

The table contains W0 = 402 cm and W1 = 394 cm, each with UTC timestamp, station/datum IDs and provisional flag. A comparison panel reports `Change: −8 cm / Änderung: −8 cm`; it refuses an unreviewed datum change. “Download data and method / Daten und Methode herunterladen” would export these two records, reference R1, evidence revision IDs, selected query, extraction time, units, missing intervals, source URLs, normalization and interpretation versions. CSV numbers remain canonical; the UI previews locale formatting. No download is implemented in checkpoint 1.

New professional tools are bounded multi-series comparisons and reproducible exports, not operator diagnostics or a larger default dashboard. Each series keeps its own station, scale and averaging period; no composite score or average of raw heights across gauges appears.

## Initial information budget and ordering

1. Validate evidence, source rights, place relationship, quality and freshness before ranking. Rejected readings and unknown/ambiguous matches cannot create a local-condition headline. A stale selected topic displays a dated availability notice in its slot; it never keeps a current-condition label.
2. If an approved source later supplies an active official restriction with a verified place match and validity interval, show a public notice before the findings. No such feed is selected here. Its presence must never imply that all other places are unrestricted.
3. First slot: one eligible finding for the selected topic. Within river level prefer a valid reference comparison plus compatible change; fall back to reference only, change only, or a plain dated reading in that order. Missing components remove the relevant clause. Do not call a reading “normal” without a source-defined comparison.
4. Second and optional third slots: one finding per other topic, in stable order weather, air, soil moisture, bathing reports, drinking-water reports. Skip unavailable topics. Annual reports appear only as explicitly dated reporting context, never as current observations. Show at most one historical reporting card in the initial view. At most three total slots, including a selected-topic availability notice; fewer is acceptable.
5. Avoid reordering according to raw magnitude, severity scores or retrieval time. Break ties by configured representative association, then stable entity ID. Tied uncertain candidates require a choice, not a hidden distance tie-break. Topic-specific details expose other eligible findings.

No fourth “overall health” badge. Source identity, evidence date/window, provisional/model/report labels and significant gaps accompany each visible finding. Retrieval/cache diagnostics remain in expandable provenance. Loading skeletons contain no numeric placeholders. Failed updates retain clearly dated valid evidence with an update notice.

## Three free tiers and transition

This proposed matrix is additive. `Yes` describes the target design, not a feature already delivered.

| Capability | Guest | Signed-in | Professional (free) |
| --- | --- | --- | --- |
| Search, place overview, one map topic, topic details | Yes | Yes | Yes |
| Sources, dates, methods supporting visible claims, missing/stale/quality notices | Yes | Yes | Yes |
| Any supported official restriction | Yes | Yes | Yes |
| Existing most recent 24-hour chart/table | Yes | Yes | Yes |
| Existing water/rainfall extended history | Sign-in required | Preserve: API up to 31 days hourly / 366 days daily; UI 7/30/365 days | Same floor |
| Save/remove/default places and account management | Sign-in required | Yes, private | Yes, private |
| Language preference | Local browser preference | Same; account sync undecided | Same |
| Basic evidence and source-reference definitions | Yes | Yes | Yes |
| New bounded multi-series investigations, reproducible exports | No | No | Yes, once assignment approved |
| Ingestion administration or operational diagnostics | No | No | No; separate operator authorization |

Current `/details` is authenticated and includes gauge-zero/reference metadata. The proposal makes enough reference/method metadata public to substantiate every public claim, without moving saved places or private account data into public responses. Existing signed-in `/history` limits and valid stored history remain available after professional access arrives; signing up earlier or declining professional access must not remove them. Retain Keycloak subjects and old place IDs through explicit aliases. New topics need a reviewed history policy rather than inheriting a guessed entitlement.

Professional assignment is unresolved. Proposed review option: free self-service opt-in represented by a backend-enforced capability; alternative: administrator assignment for an initial pilot. No email-domain inference, automatic promotion of existing accounts, or billing. See decisions D3 and D4 before checkpoint 7.

## Review and stop

Review the two-finding first view, the additive capability matrix, and the bounded source subset. Map choice, professional assignment and unverified source details remain in the decision log. The [acceptance cases](environmental-evidence-contract.md#acceptance-examples) specify how incomplete evidence changes the wording. Checkpoint 2 begins only on a new instruction; this proposal does not authorize a schema or interface rebuild.
