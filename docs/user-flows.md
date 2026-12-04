# User flows

## Explore a place

```mermaid
flowchart LR
    Open[Open Explore] --> Search[Type at least two characters]
    Search --> Choose[Choose a result or press Enter]
    Choose --> City[City name and topic readings]
    City --> Topic[Open a topic]
    Topic --> Source[Inspect the source station]
    Topic --> Trends[Open Trends]
    City --> Marker[Select a map station]
```

Places can also be selected directly from map labels or the sidebar search. Station markers appear only after selecting a place, using its nearby candidates. Before selection, canonical municipality labels and topic status summaries keep the map useful without overlapping station labels. Topic filters narrow the markers. Hover for a preview, or tap/select a station to pin it; View station opens details and View trends opens its history.

Search covers cities, towns, villages and other names in the imported German place index. Results include administrative context to distinguish duplicate names. The map and topic overview show nearby station readings, not a city-wide average.

A topic detail shows the reading, a short assessment, station and age. Supporting explanations and other stations expand on request. History is on Trends. Expanding other stations adds content to the sidebar without a nested scroll list.

## Explore history

```mermaid
flowchart LR
    Trends[Trends] --> Topic[Choose a topic]
    Topic --> Station[Choose a station]
    Station --> Air{Air topic?}
    Air -->|Yes| Pollutant[Choose a pollutant]
    Air -->|No| Period[Choose 7, 30, 90 or 365 days]
    Pollutant --> Period
    Period --> Chart[Read chart and daily table]
    Chart --> Evidence[Inspect coverage and source details]
```

Trends keeps the selected place when present. A station link also works without a selected place and keeps the exact station. Station and pollutant choices are included in the URL. The period control changes the requested history. Rainfall offers rolling 24-hour values or hourly observations with complete daily totals.

Daily and weekly comparisons are independent. A reading can be down since yesterday and up since last week. Seasonal and record context appears only when there is enough compatible history. Missing days remain gaps.

## Save and pin places

```mermaid
flowchart TD
    Action[Select star or pin] --> Session{Signed in?}
    Session -->|No| Login[Choose sign-in method]
    Login --> Return[Return to the selected page]
    Return --> Save[Apply the pending save]
    Session -->|Yes| Save
    Save --> Star[Star saves the place]
    Save --> Pin[Pin also makes it the default]
    Pin --> Default[Default opens when no place is selected]
```

Hover or keyboard focus reveals actions in desktop search results. Touchscreens show them directly. Removing a save or pin asks for confirmation. Unpinning keeps the place saved. Clear search to see saved places; Account also lets users change the default or remove saves.

## Account and preferences

Account opens sign-in when needed. Signed-in users can edit their name and change their password in the app. Email changes and password recovery appear only when email capability is configured. Administrators open `/admin` directly for audited user/session management; there is no administration sidebar link.

English/German and light/dark preferences are stored in the browser. Press **D** to switch theme when not editing a field. These preferences do not require an account.

Main routes are `/` for Explore, `/trends`, `/account` and `/login`. `/places` redirects older links. Public readings and history are available without sign-in.
