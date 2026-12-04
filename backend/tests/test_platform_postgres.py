"""Opt-in PostGIS contracts and transactional writes on a disposable test database."""

import os
import unittest
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from backend.api.app import create_app
from backend.repositories.environment import cache_generation
from backend.platform.adapters import Batch, Sample, Station
from backend.platform.storage import record_window, store_catalog, store_samples
from backend.platform.sync import pending_windows, run_source

DATABASE = os.getenv("DROPLET_TEST_DATABASE_URL")
DAY = datetime(2026, 10, 16, tzinfo=UTC)
HOUR = timedelta(hours=1)


@unittest.skipUnless(DATABASE, "Set DROPLET_TEST_DATABASE_URL for PostGIS integration tests")
class PlatformPostGISTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine(DATABASE)
        if not engine.url.database.endswith(("_test", "_empty", "_upgrade", "_restore")):
            raise ValueError("Use an isolated Droplet test database")
        self.engine = engine
        self.addCleanup(engine.dispose)
        connection = engine.connect()
        self.addCleanup(connection.close)
        transaction = connection.begin()
        self.addCleanup(transaction.rollback)

        @contextmanager
        def sessions():
            with Session(connection, join_transaction_mode="create_savepoint") as session:
                yield session
                session.commit()

        self.sessions = sessions
        self.enterContext(patch("backend.api.platform_routes.session_scope", sessions))
        self.client = self.enterContext(TestClient(create_app()))
        provider_id = "fixture-" + uuid4().hex
        self.station = "dwd:" + provider_id
        self.dataset = "dwd.hourly_precipitation"
        with sessions() as session:
            store_catalog(session, "dwd", [
                Station(provider_id, "Station fixture", 52.52, 13.405, {self.dataset: ("precipitation",)})
            ], DAY)

    def sample(self, end, value, quality="provisional"):
        return Sample("precipitation", end - HOUR, end, value, "hourly", quality, "https://example.test/data")

    def test_idempotency_revision_and_complete_rainfall_totals(self):
        points = [self.sample(DAY + i * HOUR, 0) for i in range(1, 25)]
        with self.sessions() as session:
            store_samples(session, self.station, self.dataset, points)
            store_samples(session, self.station, self.dataset, points)
            store_samples(session, self.station, self.dataset, [self.sample(DAY + HOUR, 4, "validated")])
            store_samples(session, self.station, self.dataset, [self.sample(DAY + HOUR, 8, "provisional")])
            record_window(session, self.station, self.dataset, DAY, DAY + 24 * HOUR, "observed", 24)
            self.assertEqual(1, session.scalar(text("""
                SELECT count(*) FROM observation_revisions r JOIN observations o ON o.id=r.observation_id
                WHERE o.station_id=:station
            """), {"station": self.station}))

        params = dict(station=self.station, metric="precipitation", resolution="hourly",
                      start=DAY.isoformat(), end=(DAY + 24 * HOUR).isoformat())
        response = self.client.get("/api/v1/trends", params=params)
        self.assertEqual(200, response.status_code, response.text)
        self.assertEqual(4, response.json()["buckets"][0]["total"])
        self.assertEqual(24, response.json()["buckets"][0]["samples"])
        response = self.client.get("/api/v1/trends", params=params | {"end": (DAY + 23 * HOUR).isoformat()})
        self.assertIsNone(response.json()["buckets"][0]["total"])
        response = self.client.get("/api/v1/coverage", params=params)
        self.assertEqual(24, response.json()["series"][0]["observations"])
        self.assertEqual("observed", response.json()["windows"][0]["status"])

        first = self.client.get("/api/v1/observations", params=params | {"limit": 1}).json()
        self.assertEqual(0, first["items"][0]["value"])
        second = self.client.get("/api/v1/observations", params=params | {
            "limit": 1, "cursor": first["next_cursor"]
        }).json()
        self.assertNotEqual(first["items"][0]["id"], second["items"][0]["id"])

        stations = self.client.get("/api/v1/stations", params={
            "latitude": 52.52, "longitude": 13.405, "radius_km": 0.001,
            "source": "dwd", "metric": "precipitation",
        }).json()["items"]
        self.assertIn(self.station, {item["id"] for item in stations})

    def test_only_changed_observations_advance_city_generation(self):
        with self.sessions() as session:
            # Two cities sit inside and outside the 150 km discovery radius.
            for name, longitude in (("near", 13.4), ("far", 7)):
                session.execute(text("""
                    INSERT INTO discovery_locations(id,name,aliases,search_name,municipality,district,
                        state,ags,population,geom,release_id)
                    VALUES(:id,:id,'{}',:id,'','','','',0,ST_SetSRID(ST_MakePoint(:lon,52.5),4326),'test')
                """), {"id": name, "lon": longitude})
            def version(place):
                return cache_generation(session, ["city", "v1", place])
            before = version("near")
            far = version("far")
            store_samples(session, self.station, self.dataset, [self.sample(DAY, 1)])
            inserted = version("near")
            self.assertNotEqual(before, inserted)
            self.assertEqual(far, version("far"))
            store_samples(session, self.station, self.dataset, [self.sample(DAY, 1)])
            self.assertEqual(inserted, version("near"))
            with session.begin_nested() as correction:
                store_samples(session, self.station, self.dataset, [self.sample(DAY, 2)])
                self.assertNotEqual(inserted, version("near"))
                correction.rollback()
            self.assertEqual(inserted, version("near"))

    def test_catalogue_semantics_and_membership_invalidate_only_affected_cities(self):
        from dataclasses import replace
        with self.sessions() as session:
            for id, lon in (("near", 13.4), ("far", 7)):
                session.execute(text("""
                    INSERT INTO discovery_locations(id,name,aliases,search_name,municipality,district,
                        state,ags,population,geom,release_id)
                    VALUES(:id,:id,'{}',:id,'','','','',0,ST_SetSRID(ST_MakePoint(:lon,52.5),4326),'test')
                """), {"id": id, "lon": lon})
            fixture = Station(self.station.split(":", 1)[1], "Station fixture", 52.52, 13.405,
                              {self.dataset: ("precipitation",)})
            version = lambda id: cache_generation(session, ["city", "bundle-v2", id])
            before, far = version("near"), version("far")
            store_catalog(session, "dwd", [fixture], DAY + HOUR)
            self.assertEqual(before, version("near"))
            store_catalog(session, "dwd", [replace(fixture, name="Renamed")], DAY + HOUR)
            renamed = version("near")
            self.assertNotEqual(before, renamed)
            self.assertEqual(far, version("far"))
            store_catalog(session, "dwd", [replace(fixture, active=False)], DAY + HOUR)
            removed = version("near")
            self.assertNotEqual(renamed, removed)
            store_catalog(session, "dwd", [replace(fixture, longitude=7)], DAY + HOUR)
            self.assertEqual(removed, version("near"))
            self.assertNotEqual(far, version("far"))

    @unittest.skipUnless(os.getenv("DROPLET_TEST_REDIS_URL"), "Requires isolated Redis")
    def test_visits_are_deduplicated_and_warm_set_uses_municipality_demand(self):
        from redis import Redis
        from backend.cache.popularity import record_visit, warm_places
        cache = Redis.from_url(os.environ["DROPLET_TEST_REDIS_URL"])
        self.addCleanup(cache.close)
        with self.sessions() as session:
            for id, ags, name in (("bkg:berlin", "11000000", "Berlin"),
                                  ("bkg:city", "99999999", "Visited city"),
                                  ("bkg:district", "99999999", "District")):
                session.execute(text("""
                    INSERT INTO discovery_locations(id,name,aliases,search_name,municipality,district,
                        state,ags,population,geom,release_id)
                    VALUES(:id,:name,'{}',:name,'Visited city','','',:ags,0,
                        ST_SetSRID(ST_MakePoint(13.4,52.5),4326),'test')
                """), {"id": id, "ags": ags, "name": name})
            # No eligible demand: start with population seeds.
            self.assertEqual("Berlin", warm_places(session)[0][0]["name"])
            for _ in range(3):
                token = str(uuid4())
                self.assertTrue(record_visit(session, "bkg:city", token, redis=cache))
                self.assertFalse(record_visit(session, "bkg:district", token, redis=cache))
            self.assertFalse(record_visit(session, "missing", str(uuid4()), redis=cache))
            selected, _ = warm_places(session)
            self.assertEqual(("Visited city", 3), (selected[0]["name"], selected[0]["visits"]))
            with patch("backend.api.discovery_routes.session_scope", self.sessions), \
                    patch("backend.cache.environment.client", return_value=cache):
                overview = self.client.get("/api/discovery/locations/bkg:city?topic=all").json()
                water = self.client.get("/api/discovery/locations/bkg:city?topic=water").json()
                self.assertEqual("miss", overview["meta"]["cache"])
                self.assertEqual("hit", water["meta"]["cache"])
                self.assertEqual(overview["topics"]["water"]["stationIds"],
                                 [row["id"] for row in water["stations"]])
                self.assertEqual(3, session.scalar(text("SELECT visits FROM city_visit_days WHERE ags='99999999'")))
            # Demand outside the rolling window must no longer displace the seed.
            session.execute(text("UPDATE city_visit_days SET day=CURRENT_DATE-7 WHERE ags='99999999'"))
            self.assertEqual("Berlin", warm_places(session)[0][0]["name"])

    def test_assessment_uses_current_revision_and_respects_withdrawal(self):
        from datetime import UTC, datetime
        end = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
        before = end - 24 * HOUR
        with self.sessions() as session:
            store_samples(session, self.station, self.dataset, [self.sample(before, 2), self.sample(end-168*HOUR, 4), self.sample(end, 0)])
        params = dict(station=self.station, metric="precipitation", resolution="hourly")
        response = self.client.get("/api/v1/assessments", params=params)
        self.assertEqual(200, response.status_code, response.text)
        result = response.json()
        self.assertEqual("current", result["availability"])
        self.assertEqual(-2, result["change"]["delta"])
        self.assertEqual(-4, result["week_change"]["delta"])
        self.assertEqual("insufficient", result["history_status"])
        self.assertIsNone(result["seasonal"])
        with self.sessions() as session:
            store_samples(session, self.station, self.dataset, [self.sample(end, 1, "validated")])
        corrected = self.client.get("/api/v1/assessments", params=params).json()
        self.assertEqual(-1, corrected["change"]["delta"])
        self.assertEqual(2, corrected["current"]["revision"])
        with self.sessions() as session:
            withdrawal = self.sample(end, None, "withdrawn")
            withdrawal.flags["archiveQuality"] = "validated"
            store_samples(session, self.station, self.dataset, [withdrawal])
        withdrawn = self.client.get("/api/v1/assessments", params=params).json()
        self.assertEqual("withdrawn", withdrawn["availability"])
        self.assertIsNone(withdrawn["change"])
        self.assertEqual(422, self.client.get("/api/v1/assessments", params=params | {"resolution": "instant"}).status_code)
        self.assertEqual(404, self.client.get("/api/v1/assessments", params=params | {"station": "missing"}).status_code)

    def test_assessment_seasonal_projection_has_one_vote_per_day(self):
        from calendar import monthrange
        end = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
        history = []
        for year in range(end.year-5, end.year):
            for day in range(1, monthrange(year, end.month)[1]+1):
                stamp = datetime(year, end.month, day, end.hour, tzinfo=UTC)
                history.extend([self.sample(stamp, 10), self.sample(stamp+HOUR/2, 1000)])
        with self.sessions() as session:
            store_samples(session, self.station, self.dataset, history+[self.sample(end, 0)])
        response = self.client.get("/api/v1/assessments", params=dict(
            station=self.station, metric="precipitation", resolution="hourly"))
        self.assertEqual(200, response.status_code, response.text)
        result = response.json()
        self.assertEqual("sufficient", result["history_status"])
        self.assertEqual("below", result["seasonal"]["classification"])
        self.assertEqual(len(history)//2, result["seasonal"]["samples"])
        self.assertEqual(10, result["seasonal"]["median"])
        self.assertIsNone(result["record"])

    def test_assessment_recent_baseline_can_cross_midnight(self):
        from backend.platform.assessments import read_assessment
        end = DAY + HOUR/4
        with self.sessions() as session:
            store_samples(session, self.station, self.dataset, [
                self.sample(end-24.5*HOUR, 2), self.sample(end, 0)])
            result = read_assessment(session, self.station, "precipitation", "hourly", now=end)
        self.assertEqual(-2, result["change"]["delta"])
        self.assertEqual(24.5, result["change"]["elapsed_hours"])

    def test_failed_window_does_not_commit_a_checkpoint(self):
        with self.sessions() as session:
            record_window(session, self.station, self.dataset, DAY, DAY + HOUR, "failed",
                          detail="provider timeout", backfill=True)
            checkpoint = session.execute(text("""
                SELECT succeeded_at,attempts FROM synchronization_windows WHERE station_id=:station
            """), {"station": self.station}).one()
            self.assertEqual((None, 1), checkpoint)
            store_samples(session, self.station, self.dataset, [self.sample(DAY + HOUR, 0)])
            record_window(session, self.station, self.dataset, DAY, DAY + HOUR, "observed", 1,
                          backfill=True)
        with self.sessions() as session:
            checkpoint = session.execute(text("""
                SELECT succeeded_at,attempts FROM synchronization_windows WHERE station_id=:station
            """), {"station": self.station}).one()
            self.assertIsNotNone(checkpoint.succeeded_at)
            self.assertEqual(2, checkpoint.attempts)

    def test_recent_sync_excludes_backfill_and_advances_empty_station_checks(self):
        with self.sessions() as session:
            for hour in range(48):
                record_window(session, self.station, self.dataset, DAY + hour * HOUR,
                              DAY + (hour + 1) * HOUR, 'observed', 1, backfill=True)
            record_window(session, self.station, self.dataset, DAY - 2 * HOUR,
                          DAY - HOUR, 'failed', backfill=True)
            record_window(session, self.station, self.dataset, DAY + 49 * HOUR,
                          DAY + 50 * HOUR, 'failed')
            record_window(session, self.station, self.dataset, DAY + 50 * HOUR,
                          DAY + 51 * HOUR, 'no_data')
            pending, checkpoints = pending_windows(session, 'dwd')
            key = self.station, self.dataset
            self.assertEqual(1, len(pending[key]))
            self.assertFalse(pending[key][0]['backfill'])
            self.assertEqual(DAY + 49 * HOUR, pending[key][0]['start_at'])
            self.assertEqual(DAY + 51 * HOUR, checkpoints[key])
            resumed, _ = pending_windows(session, 'dwd', backfill=True)
            complete = [window for window in resumed[key] if window['backfill']]
            self.assertEqual(1, len(complete))
            self.assertEqual((DAY, DAY + 48 * HOUR),
                             (complete[0]['start_at'], complete[0]['end_at']))

    def test_resuming_backfill_skips_committed_stations(self):
        dataset = "dwd.hourly_temperature"
        prefix = uuid4().hex
        attempts = []

        class Provider:
            id = "dwd"
            grouped = False
            batch_size = timedelta(days=400)
            lookback = timedelta(days=3650)
            overlap = timedelta(days=7)
            publication_delay = timedelta(0)
            failing = True

            def stations(self, _client, _now):
                return [Station(prefix + name, name, 52.5, 13.4, {dataset: ("temperature",)})
                        for name in ("first", "second")]

            def fetch(self, _client, _dataset, stations, _start, end):
                station, = stations
                attempts.append(station.name)
                if self.failing and station.name == "second":
                    raise ValueError("simulated station failure")
                return Batch({station.provider_id: [
                    Sample("temperature", end, end, 0, "hourly", "provisional", "https://example.test")
                ]})

        with patch.dict("backend.platform.sync.ADAPTERS", {"dwd": Provider}), patch(
            "backend.platform.sync.session_scope", self.sessions
        ), patch("backend.models.database.engine", self.engine):
            first = run_source("dwd", years=1, until=DAY)
            self.assertEqual(("partial", 1, 1), (first["status"], first["rows"], first["failed"]))
            Provider.failing = False
            second = run_source("dwd", years=1, until=DAY)
            self.assertEqual(("succeeded", 1), (second["status"], second["rows"]))
            third = run_source("dwd", years=1, until=DAY)
            self.assertEqual({"source": "dwd", "status": "succeeded"}, third)
        self.assertEqual(["first", "second", "second"], attempts)
