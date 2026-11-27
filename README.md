# Droplet

Droplet shows river level, river flow, rainfall, air temperature and air quality for places in Germany. Search for a city and press **Enter** to open the first match, or choose a result from the list. The overview shows each reading’s station and age. Select a reading for its assessment, source and coverage gaps. Open **Trends** for a full-width comparison, choose a station or air pollutant, and explore 7 to 365 days of history. Daily and weekly changes are shown independently; seasonal and record comparisons require sufficient compatible history. A nearby river gauge reports conditions at that gauge.

Sign in to save a city from its overview or a sidebar search result. Hover over a result or focus it with the keyboard to reveal the star and pin. Touchscreens show both controls directly. Pinning a city also saves it. Clear the sidebar search to see your saved cities. A star marks a saved city in the list and in search results. A pin marks the default city that opens in **Explore**. Select a star or pin in the sidebar or city header to remove it. Droplet asks for confirmation. Unpinning keeps the city saved. In **Account**, you can choose a different default or remove a city from your list.

Use the theme button beside the language selector or press **D** to switch between light and dark. The app supports English and German.

- [Map and station discovery](docs/map-discovery.md)
- [Local development and operations](docs/local-development.md)
- [Station condition assessments](docs/condition-assessments.md)
- [Public API](docs/api.md)
- [Architecture assessment](docs/architecture-assessment.md)
- [Production migration and rollback](deploy/jarvis/README.md)

The first sources are PEGELONLINE for river level and discharge, DWD for rainfall and temperature, and UBA Luftdaten for air pollution. Data is stored in PostgreSQL with PostGIS. Keycloak handles sign-in and keeps saved places private.
