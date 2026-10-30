import os
from datetime import UTC, datetime

from backend.models.database import engine, session_scope
from backend.models.water_migrations import migrate_water_schema
from backend.repositories.water import persist_observations
from backend.services.water_sources import fetch_measured_observations
from backend.workers.celery_app import celery_app


def _refresh(family):
    from backend.services.environment_ingestion import ingest_product
    migrate_water_schema(engine)
    from backend.services.weather_expansion import fetch_temperature
    return ingest_product(family, engine, session_scope, fetch_temperature if family == "temperature" else fetch_measured_observations)


@celery_app.task(name="droplet.refresh_gauge_observations", soft_time_limit=300, time_limit=330)
def refresh_gauge_observations():
    return _refresh("water")


@celery_app.task(name="droplet.refresh_rainfall_observations", soft_time_limit=1200, time_limit=1230)
def refresh_rainfall_observations():
    return _refresh("rainfall")


@celery_app.task(name="droplet.refresh_temperature_observations", soft_time_limit=1200, time_limit=1230)
def refresh_temperature_observations():
    return _refresh("temperature")


@celery_app.task(name="droplet.refresh_water_observations")
def refresh_water_observations():
    """Compatibility/manual entry point; beat schedules each family independently."""
    return {"water": refresh_gauge_observations(), "rainfall": refresh_rainfall_observations(),
            "temperature": refresh_temperature_observations()}


if __name__ == "__main__":
    print(refresh_water_observations())


@celery_app.task(name="droplet.backfill_water_observations")
def backfill_water_observations():
    """Explicit bootstrap/recovery job; normal restarts never reseed data."""
    import requests
    from sqlalchemy import select
    from backend.models.water import RainfallObservation
    from backend.services import environmental_sources as sources
    from backend.services.water_catalog import TARGETS, configured_station
    from backend.services.water_sources import SOURCE_ERRORS
    from backend.services.water_backfill import backfill_region
    migrate_water_schema(engine)
    now = datetime.now(UTC)
    results = {}
    with requests.Session() as http:
        stations = sources._get_json(http, sources.PEGELONLINE_URL, {
            "includeTimeseries": "true", "includeCurrentMeasurement": "true",
            "includeCharacteristicValues": "true",
        }, 30)
        for region_id, target in TARGETS.items():
            try:
                station = configured_station(stations, region_id, target)
            except SOURCE_ERRORS:
                station = None
            with session_scope() as session:
                rain = session.scalars(select(RainfallObservation).where(RainfallObservation.region_id == region_id).order_by(RainfallObservation.window_end.desc()).limit(1)).first()
                rain_data = {key: getattr(rain, key) for key in (
                    "region_id", "station_id", "station_name", "latitude", "longitude", "source_url",
                )} if rain else None
            batch = backfill_region(region_id, station, rain_data, now, http)
            with session_scope() as session:
                results[region_id] = {**persist_observations(session, batch, now, overwrite=False), "failures": batch["failures"]}
            print(region_id, results[region_id], flush=True)
    # Restore latest source condition when an hourly backfill point shares its timestamp.
    refresh_water_observations()
    return results


@celery_app.task(name="droplet.refresh_discovery_catalog", soft_time_limit=300,time_limit=330)
def refresh_discovery_catalog():
    from backend.services.discovery_ingestion import refresh_catalog
    return refresh_catalog()


@celery_app.task(name="droplet.refresh_discovery_weather", soft_time_limit=180,time_limit=210)
def refresh_discovery_weather(station_id):
    from backend.services.discovery_ingestion import refresh_weather_station
    return refresh_weather_station(station_id)
