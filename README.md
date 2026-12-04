# Droplet

Droplet shows river level, river flow, rainfall, air temperature and air quality near places in Germany. Each reading keeps its station, measurement time and source. Trends provides history and supported comparisons; nearby data is not a city-wide measurement.

Browsing is public. Sign in to save places, choose a default and manage your profile. The app supports English/German and light/dark themes.

The optimized runtime from `main` is live at [droplet.oguzkabasakal.com](https://droplet.oguzkabasakal.com/). Start with the [documentation index](docs/README.md).

- [Run locally](docs/local-development.md)
- [User flows](docs/user-flows.md)
- [Architecture](docs/architecture.md)
- [System design](docs/system-design.md)
- [API](docs/api.md)
- [Testing](docs/testing.md)

Data comes from PEGELONLINE, DWD and UBA. React renders the interface; FastAPI serves stored data; systemd timers launch short-lived Python imports; PostgreSQL/PostGIS stores measurements, geography and accounts; Redis caches public views and warms 20 cities selected by population and recent visits; Better Auth handles sessions and credentials.

See [architecture history and compatibility](docs/architecture-assessment.md) before changing retained upgrade helpers. Use [Jarvis deployment](deploy/jarvis/README.md) for release updates and [operations](deploy/jarvis/operations.md) for monitoring.
