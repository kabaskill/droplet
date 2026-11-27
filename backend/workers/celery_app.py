import os

from celery import Celery
from celery.schedules import crontab

celery_app = Celery(
    "droplet",
    backend=os.getenv("CELERY_RESULT_BACKEND", os.getenv("REDIS_URL", "redis://localhost:6379/1")),
    broker=os.getenv("CELERY_BROKER_URL", os.getenv("REDIS_URL", "redis://localhost:6379/0")),
    include=["backend.tasks.sources"],
)


DEFAULT_SCHEDULES = {"pegelonline": "15 * *", "uba": "35 * *", "dwd": "45 3,15 *"}


def provider_schedule(source):
    minute, hour, weekday = os.getenv(f"DROPLET_{source.upper()}_SCHEDULE", DEFAULT_SCHEDULES[source]).split()
    return crontab(minute=minute, hour=hour, day_of_week=weekday)


celery_app.conf.update(
    timezone="Europe/Berlin",
    enable_utc=True,
    broker_connection_retry_on_startup=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    broker_transport_options={"visibility_timeout": 86400},
    task_track_started=True,
    beat_schedule={
        f"sync-{source}": {
            "task": "droplet.sync_source", "schedule": provider_schedule(source), "args": (source,)
        }
        for source in ("pegelonline", "dwd", "uba")
    },
)
