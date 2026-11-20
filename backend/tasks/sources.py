from sqlalchemy.exc import InterfaceError, OperationalError

from backend.platform.sync import run_source
from backend.workers.celery_app import celery_app


@celery_app.task(
    name="droplet.sync_source",
    autoretry_for=(InterfaceError, OperationalError),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=4,
)
def sync_source(source):
    # Provider window retries belong to the runner. Retry the task here if
    # a connection failure prevents it from loading or recording a checkpoint.
    return run_source(source)
