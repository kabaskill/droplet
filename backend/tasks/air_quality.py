from backend.workers.celery_app import celery_app

@celery_app.task(name="droplet.refresh_uba_air", soft_time_limit=300, time_limit=330,
               autoretry_for=(Exception,), retry_backoff=60, retry_backoff_max=900,
               retry_jitter=True, max_retries=2)
def refresh_uba_air():
    from backend.services.air_quality import refresh_air
    return refresh_air()
