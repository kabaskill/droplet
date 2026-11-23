"""One independently locked job per product; the request path never calls upstream."""
import threading
from contextlib import contextmanager
from sqlalchemy import text
from backend.services.environment_contracts import PRODUCTS

_local_locks = {family: threading.Lock() for family in PRODUCTS}


@contextmanager
def product_lock(engine, family):
    """Session advisory lock has no expiring lease and releases on connection loss.

    SQLite is a single-process test/development fallback; deployed workers use PG.
    Persistence also serializes its short revision transaction independently.
    """
    if engine.dialect.name == "postgresql":
        with engine.connect() as connection:
            key = 7342060920 + list(PRODUCTS).index(family)
            acquired = connection.scalar(text("SELECT pg_try_advisory_lock(:key)"), {"key": key})
            try:
                yield bool(acquired)
            finally:
                if acquired:
                    connection.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": key})
    else:
        lock = _local_locks[family]
        acquired = lock.acquire(blocking=False)
        try:
            yield acquired
        finally:
            if acquired:
                lock.release()
