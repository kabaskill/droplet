"""Opt-in destructive rehearsal on a restored baseline clone ending in _restore.

Supply CHECKPOINT_RESTORE_DATABASE_URL explicitly. Never point this at the app DB.
Run once per newly restored pre-checkpoint-3 backup; fixtures remain in the clone.
"""
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.orm import Session

from backend.models.environment import EvidenceRevision
from backend.models.environment_rollback import rollback_foundation
from backend.models.water import RainfallObservation, SavedPlace, WaterObservation
from backend.models.water_migrations import migrate_water_schema
from backend.repositories.environment import generation, rotate_cache_namespace
from backend.repositories.water import persist_observations
from backend.services.environment_ingestion import product_lock
from backend.tests.test_water_observations import NOW, water


def verify(engine):
    if engine.dialect.name != "postgresql" or not engine.url.database.endswith("_restore"):
        raise ValueError("Use an isolated PostgreSQL restore clone ending in _restore")
    if "environment_versions" in inspect(engine).get_table_names():
        raise ValueError("Rehearsal requires a freshly restored pre-checkpoint-3 database")

    def baseline():
        with Session(engine) as session:
            return {
                "counts": [session.scalar(select(func.count()).select_from(model))
                           for model in (WaterObservation, RainfallObservation)],
                "places": sorted((row.user_subject, row.region_id, row.is_default)
                                 for row in session.scalars(select(SavedPlace))),
            }

    before = baseline()
    assert sum(before["counts"]) > 0, "Restore a representative measured-data backup"
    migrate_water_schema(engine)
    migrate_water_schema(engine)
    assert baseline() == before
    with Session(engine) as session:
        revisions = session.scalars(select(EvidenceRevision)).all()
        assert revisions and all(row.audit_basis == "legacy_import" and row.original is None for row in revisions)
        old_namespace = generation(session)[0]
        rotate_cache_namespace(session)
        session.commit()
        assert generation(session)[0] != old_namespace
    print("Migration idempotent; measured data and saved/default places preserved; cache namespace rotated", flush=True)

    rollback_foundation(engine)
    assert baseline() == before
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM water_schema_versions")) == 2
    migrate_water_schema(engine)
    print("Rollback preserves baseline data and permits re-upgrade", flush=True)

    with product_lock(engine, "water") as acquired:
        assert acquired
        with product_lock(engine, "water") as overlap:
            assert not overlap
        with product_lock(engine, "rainfall") as other:
            assert other
    with product_lock(engine, "water") as released:
        assert released
    print("PostgreSQL product locks exclude overlap, allow other product and release", flush=True)

    barrier = Barrier(2)

    def writer(value):
        barrier.wait(timeout=10)
        with Session(engine) as session:
            persist_observations(session, {"water": [water(value, station_id="checkpoint3-fixture")], "rainfall": []},
                                 NOW, retention_days=0)
            session.commit()

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(writer, [391, 392]))
    with Session(engine) as session:
        rows = session.scalars(select(WaterObservation).where(WaterObservation.station_id == "checkpoint3-fixture")).all()
        assert len(rows) == 1
        revisions = session.scalars(select(EvidenceRevision).where(EvidenceRevision.normalization_version == "measured/2")).all()
        assert len(revisions) == 2
        assert sorted(row.revision_number for row in revisions) == [1, 2]
    print("Concurrent upserts produce one compatibility row and two serialized immutable revisions", flush=True)


if __name__ == "__main__":
    engine = create_engine(os.environ["CHECKPOINT_RESTORE_DATABASE_URL"])
    try:
        verify(engine)
    finally:
        engine.dispose()
