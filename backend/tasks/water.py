from backend.workers.celery_app import celery_app

@celery_app.task(name="droplet.refresh_discovery_catalog", soft_time_limit=300,time_limit=330)
def refresh_discovery_catalog():
    from backend.services.discovery_ingestion import refresh_catalog
    return refresh_catalog()


@celery_app.task(name="droplet.refresh_discovery_weather", soft_time_limit=180,time_limit=210)
def refresh_discovery_weather(station_id):
    from backend.services.discovery_ingestion import refresh_weather_station
    return refresh_weather_station(station_id)
