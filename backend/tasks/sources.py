from backend.platform.sync import run_source
from backend.workers.celery_app import celery_app


@celery_app.task(name="droplet.sync_source")
def sync_source(source):
    # Window-level errors and retries are persisted by run_source. Do not retry
    # an entire national import when a single station or request fails.
    return run_source(source)
