"""Deterministic foundation acceptance; no network or manufactured production data."""
import unittest
from datetime import timedelta
from unittest.mock import patch

from redis.exceptions import ConnectionError
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from backend.cache.environment import cached_view
from backend.models.environment import DatasetRelease, EvidenceRevision, GaugeRevision, ObservationLink, ObservationSeries, RainRevision, SourceEntity, ValidationIssue
from backend.models.water import WaterObservation, SavedPlace
from backend.models.water_migrations import migrate_water_schema, versions
from backend.repositories.environment import expire_observation_raw, generation, promote_release, register_release, rotate_cache_namespace
from backend.repositories.water import freshness, persist_observations
from backend.services.water_sources import parse_rainfall_product
from backend.tests.test_water_observations import NOW, water, rain, rain_text, WaterDatabaseCase


class MemoryCache:
    def __init__(self):
        self.entries = {}
        self.locks = {}
    def set(self, key, value, nx=False, px=None):
        if nx and key in self.locks:
            return False
        self.locks[key] = value
        return True
    def eval(self, script, count, *args):
        lock = args[0]
        token = args[count]
        if self.locks.get(lock) != token:
            return 0
        if count == 2:
            self.entries[args[1]] = args[count + 2]
        else:
            del self.locks[lock]
        return 1
    def get(self, key):
        return self.entries.get(key, self.locks.get(key))
    def setex(self, key, ttl, value):
        self.entries[key] = value


class UnavailableCache(MemoryCache):
    def get(self, key):
        raise ConnectionError("test outage")


class EvidenceTests(WaterDatabaseCase):
    def count(self, model):
        return self.session.scalar(select(func.count()).select_from(model))

    def test_identity_is_independent_of_discovery_area_and_import_is_idempotent(self):
        self.persist([water(), water(region_id="hesse")])
        self.persist([water()])
        self.assertEqual(1, self.count(SourceEntity))
        self.assertEqual(1, self.count(ObservationSeries))
        self.assertEqual(1, self.count(EvidenceRevision))
        self.assertEqual(2, self.count(ObservationLink))

    def test_corrections_and_reversions_keep_immutable_revision_chain(self):
        for value in (394, 396, 394):
            self.persist([water(value)])
        revisions = self.session.scalars(select(EvidenceRevision).order_by(EvidenceRevision.revision_number)).all()
        self.assertEqual([1, 2, 3], [r.revision_number for r in revisions])
        self.assertEqual(revisions[0].id, revisions[1].supersedes)
        self.assertEqual(revisions[1].id, revisions[2].supersedes)
        self.assertEqual([394, 396, 394], [self.session.get(GaugeRevision, r.id).level_cm for r in revisions])
        self.assertEqual(1, self.count(WaterObservation))

    def test_quality_flags_and_original_are_retained_without_promoting_unknown(self):
        row = water()
        row["_evidence"]["quality"] = "provisional"
        self.persist([row])
        revision = self.session.scalars(select(EvidenceRevision)).one()
        self.assertEqual("provisional", revision.quality)
        self.assertEqual("low", revision.source_flags["stateMnwMhw"])
        self.assertEqual(394, revision.original["station"]["timeseries"][0]["currentMeasurement"]["value"])
        row["_evidence"]["quality"] = "validated"
        self.persist([row])
        self.assertEqual(2, self.count(EvidenceRevision))

    def test_datum_change_creates_distinct_series(self):
        self.persist([water()])
        self.persist([water(gauge_zero={"value": 300, "unit": "m. ü. NHN", "validFrom": "2026-09-01"})])
        self.assertEqual(2, self.count(ObservationSeries))
        self.assertEqual(2, self.count(GaugeRevision))

    def test_invalid_rows_quarantined_while_valid_topic_survives(self):
        invalid = [water(value) for value in (0, 0, 0, 0)]
        for row, value in zip(invalid, [None, True, float("nan"), float("inf")]):
            row["level_cm"] = value
        invalid += [water(observed_at=NOW.replace(tzinfo=None)), water(observed_at=NOW + timedelta(hours=1))]
        counts = persist_observations(self.session, {"water": invalid, "rainfall": [rain(0)]}, NOW)
        self.session.commit()
        self.assertEqual(6, counts["rejected"])
        self.assertEqual(6, self.count(ValidationIssue))
        self.assertEqual(0, self.count(WaterObservation))
        self.assertEqual(1, self.count(RainRevision))
        self.assertEqual(0, self.session.scalars(select(RainRevision)).one().total_mm)

    def test_incomplete_window_is_not_persisted(self):
        counts = persist_observations(self.session, {"water": [], "rainfall": [rain(window_start=NOW - timedelta(hours=23))]}, NOW)
        self.assertEqual(1, counts["rejected"])
        self.assertEqual(0, self.count(RainRevision))

    def test_conflicting_hour_cannot_be_repaired_by_a_third_duplicate(self):
        raw = rain_text() + "\n1234;2026091612;1;1;eor\n1234;2026091612;1;0;eor"
        with self.assertRaises(ValueError):
            parse_rainfall_product(raw, "01234", NOW)

    def test_freshness_boundary_is_exact_and_future_is_not_current(self):
        self.assertEqual("current", freshness(NOW, NOW + timedelta(hours=2))["status"])
        self.assertEqual("stale", freshness(NOW, NOW + timedelta(hours=2, microseconds=1))["status"])
        self.assertEqual("stale", freshness(NOW + timedelta(hours=1), NOW)["status"])


    def test_raw_retention_preserves_typed_revisions_and_original_hash(self):
        self.persist([water()])
        revision = self.session.scalars(select(EvidenceRevision)).one()
        original_hash = revision.original_hash
        expire_observation_raw(self.session, "water", NOW + timedelta(days=31))
        self.session.commit()
        self.session.expire_all()
        self.assertIsNone(revision.original)
        self.assertEqual(original_hash, revision.original_hash)
        self.assertEqual(394, self.session.get(GaugeRevision, revision.id).level_cm)


    def test_release_validation_failure_keeps_last_valid_release(self):
        first = register_release(self.session, "test.annual", "a" * 64, "1", "https://example.invalid", "test", NOW)
        self.assertEqual(first.id, register_release(self.session, "test.annual", "a" * 64, "1", "https://example.invalid", "test", NOW).id)
        promote_release(self.session, first.id, lambda release: None)
        self.session.commit()
        second = register_release(self.session, "test.annual", "b" * 64, "1", "https://example.invalid", "test", NOW)
        with self.assertRaises(ValueError):
            promote_release(self.session, second.id, lambda release: (_ for _ in ()).throw(ValueError("schema")))
        self.assertEqual("active", self.session.get(DatasetRelease, first.id).status)
        promote_release(self.session, second.id, lambda release: None)
        self.session.commit()
        self.assertEqual("superseded", self.session.get(DatasetRelease, first.id).status)


class CacheTests(WaterDatabaseCase):
    def test_restored_namespace_and_expired_envelope_cannot_reuse_cache(self):
        cache = MemoryCache()
        cached_view(self.session, ["test"], lambda: 1, redis=cache, now=NOW)
        self.assertEqual(2, cached_view(self.session, ["test"], lambda: 2, redis=cache, now=NOW + timedelta(seconds=61))[0])
        rotate_cache_namespace(self.session)
        self.session.commit()
        self.assertEqual("miss", cached_view(self.session, ["test"], lambda: 3, redis=cache, now=NOW + timedelta(seconds=62))[1]["status"])

    def test_committed_correction_invalidates_cache_and_rollback_does_not(self):
        self.persist([water()])
        cache = MemoryCache()
        def read():
            return cached_view(self.session, ["bavaria"], lambda: {"water": {"levelCm": self.session.scalar(select(WaterObservation.level_cm))}}, redis=cache, now=NOW)
        self.assertEqual("miss", read()[1]["status"])
        self.assertEqual("hit", read()[1]["status"])
        before = generation(self.session)
        persist_observations(self.session, {"water": [water(400)], "rainfall": []}, NOW)
        self.session.rollback()
        self.assertEqual(before, generation(self.session))
        self.assertEqual(394, read()[0]["water"]["levelCm"])
        self.persist([water(401)])
        payload, metadata = read()
        self.assertEqual("miss", metadata["status"])
        self.assertEqual(401, payload["water"]["levelCm"])

    def test_private_scopes_and_query_ranges_never_share_entries(self):
        cache = MemoryCache()
        for user in (None, "a", "b"):
            value, meta = cached_view(self.session, ["history", 1], lambda: {"owner": user}, subject=user, redis=cache)
            self.assertEqual("miss", meta["status"])
            self.assertEqual(user, value["owner"])
        _, meta = cached_view(self.session, ["history", 2], lambda: {}, subject="a", redis=cache)
        self.assertEqual("miss", meta["status"])
        self.assertEqual(4, len(cache.entries))

    def test_redis_outage_returns_database_evidence(self):
        value, meta = cached_view(self.session, ["test"], lambda: {"value": 0}, redis=UnavailableCache())
        self.assertEqual({"value": 0}, value)
        self.assertEqual("bypass", meta["status"])


    def test_invalid_cache_is_rebuilt_and_contract_version_changes_identity(self):
        cache = MemoryCache()
        cached_view(self.session, ["test"], lambda: 1, redis=cache, now=NOW)
        key = next(iter(cache.entries))
        cache.entries[key] = "not json"
        self.assertEqual(2, cached_view(self.session, ["test"], lambda: 2, redis=cache, now=NOW)[0])
        with patch("backend.cache.environment.INTERPRETATION_VERSION", "test/2"):
            self.assertEqual("miss", cached_view(self.session, ["test"], lambda: 3, redis=cache, now=NOW)[1]["status"])


class UpgradeTests(unittest.TestCase):
    def test_upgrade_backfills_honest_provenance_and_preserves_accounts(self):
        engine = create_engine("sqlite://")
        # Reconstruct the exact two-version measured-water baseline in an isolated DB.
        with engine.begin() as conn:
            from backend.models.water import RainfallObservation
            for table in (versions, WaterObservation.__table__, RainfallObservation.__table__, SavedPlace.__table__):
                table.create(conn)
            for version in ("001_measured_water_and_rainfall", "002_saved_places"):
                conn.execute(versions.insert().values(version=version, applied_at=NOW))
            values = {k: v for k, v in water(0).items() if k != "_evidence"}
            conn.execute(WaterObservation.__table__.insert().values(**values))
            conn.execute(SavedPlace.__table__.insert().values(user_subject="existing", region_id="bavaria", is_default=True))
        migrate_water_schema(engine)
        migrate_water_schema(engine)
        with Session(engine) as session:
            self.assertEqual(0, session.scalars(select(WaterObservation)).one().level_cm)
            self.assertTrue(session.get(SavedPlace, ("existing", "bavaria")).is_default)
            revision = session.scalars(select(EvidenceRevision)).one()
            self.assertEqual("legacy_import", revision.audit_basis)
            self.assertEqual("unknown", revision.quality)
            self.assertIsNone(revision.original)
        engine.dispose()


if __name__ == "__main__":
    unittest.main()
