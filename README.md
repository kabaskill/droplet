# Droplet

Droplet shows river level, river flow, rainfall, air temperature and air quality near places in Germany. Each reading keeps its station, measurement time and source. Trends provides history and supported comparisons; nearby data is not a city-wide measurement.

Browsing is public. Sign in to save places, choose a default and manage your profile. The app supports English/German and light/dark themes.

Start with the [documentation index](docs/README.md).

- [Run locally](docs/local-development.md)
- [User flows](docs/user-flows.md)
- [Architecture](docs/architecture.md)
- [System design](docs/system-design.md)
- [API](docs/api.md)
- [Testing](docs/testing.md)

Data comes from PEGELONLINE, DWD and UBA. React renders the interface; FastAPI serves stored data; Celery imports observations; PostgreSQL/PostGIS stores measurements and geography; Redis supports jobs and caching; Keycloak handles accounts.

See [migration status](docs/architecture-assessment.md) before changing retained legacy code. Local development and [production migration](deploy/jarvis/README.md) are separate workflows.
