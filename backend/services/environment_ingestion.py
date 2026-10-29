"""One independently locked job per product; the request path never calls upstream."""
import os
import threading
from contextlib import contextmanager
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select, text

from backend.models.environment import IngestionRun, SourceCheck, ValidationIssue
from backend.repositories.environment import invalidate, write_lock, expire_observation_raw
from backend.repositories.water import DISCOVERY_REGIONS, persist_observations
from backend.services.environment_contracts import PRODUCTS, POLICIES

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


def ingest_product(family, engine, sessions, fetch, now=None):
    product = PRODUCTS[family]
    with product_lock(engine, family) as acquired:
        if not acquired:
            return {"status": "already_running", "product": product}
        started = now or datetime.now(UTC)
        run_id = uuid4().hex
        with sessions() as session:
            # A previous process may have died between recording start and finish.
            # Holding the product lock proves no previous run is still active.
            for abandoned in session.scalars(select(IngestionRun).where(
                    IngestionRun.product == product, IngestionRun.status == "running")):
                abandoned.status = "interrupted"
                abandoned.finished_at = started
            session.add(IngestionRun(id=run_id, product=product, started_at=started, status="running"))
        try:
            batch = fetch(families=(family,), now=started)
        except Exception:
            # Retain the last valid evidence; expose a code, never secrets/HTTP exception text.
            batch = {"water": [], "rainfall": [], "temperature": [], "failures": {key: [family] for key in DISCOVERY_REGIONS}}
        finished = now or datetime.now(UTC)
        with sessions() as session:
            write_lock(session)
            retention = int(os.getenv("WATER_OBSERVATION_RETENTION_DAYS" if family == "water" else "RAINFALL_OBSERVATION_RETENTION_DAYS",
                                      str(POLICIES[family]["retentionDays"])))
            counts = persist_observations(session, batch, finished, retention_days=retention, run_id=run_id, families=(family,))
            if family in {"water", "temperature"}:
                from backend.repositories.weather_expansion import persist_expansion
                extra = persist_expansion(session, batch, family, finished, run_id)
                counts["rejected"] += extra.pop("rejected")
                counts.update(extra)
            rejected_places = set(session.scalars(select(ValidationIssue.place_id).where(ValidationIssue.run_id == run_id)))
            failures = {key: "source_unavailable" for key, topics in batch.get("failures", {}).items() if family in topics}
            failures.update({key: "validation_failed" for key in rejected_places if key})
            accepted_places = {row["region_id"] for row in batch[family]} - rejected_places
            for place_id in DISCOVERY_REGIONS.keys() - accepted_places:
                failures.setdefault(place_id, "source_unavailable")
            run = session.get(IngestionRun, run_id)
            run.finished_at, run.accepted, run.rejected = finished, counts[family], counts["rejected"]
            run.failures = failures
            run.status = "partial" if failures and counts[family] else "failed" if failures else "succeeded"
            for place_id in DISCOVERY_REGIONS:
                check = session.get(SourceCheck, (product, place_id))
                if not check:
                    check = SourceCheck(product=product, place_id=place_id)
                    session.add(check)
                check.last_attempt, check.run_id = finished, run_id
                if place_id in accepted_places and place_id not in failures:
                    check.last_success, check.status = finished, "succeeded"
                else:
                    check.last_failure, check.status = finished, failures.get(place_id, "source_unavailable")
            session.flush()
            expire_observation_raw(session, family, finished)
            invalidate(session, families=(family,))
            return {**counts, "status": run.status, "product": product, "runId": run_id, "sourceFailures": failures}
