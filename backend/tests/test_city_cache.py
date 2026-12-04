"""Cache coordination against real Redis, plus deterministic warm-set policy."""
import os
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Event, Lock
from unittest.mock import patch
from uuid import uuid4

from redis import Redis

from backend.cache.environment import cached_view, PUBLISH, RELEASE
from backend.cache.popularity import choose_warm_ags, SEEDS
from backend.services.environment_contracts import API_VERSION, VIEW_VERSION, INTERPRETATION_VERSION, digest


class WarmSetTests(unittest.TestCase):
    def test_population_seeds_and_minimum_demand(self):
        seeds = [ags for ags, _ in SEEDS]
        self.assertEqual(20, len(set(seeds)))
        self.assertEqual(seeds, choose_warm_ags({}))
        self.assertEqual(seeds, choose_warm_ags({"unpopular": 2}))
        self.assertEqual(["popular", *seeds[:19]], choose_warm_ags({"popular": 3}))

    def test_rolling_demand_ranking_is_bounded_and_deterministic(self):
        selected = choose_warm_ags({**{str(i): i + 3 for i in range(50)}, SEEDS[0][0]: 200})
        self.assertEqual(20, len(set(selected)))
        self.assertEqual([SEEDS[0][0], "49", "48"], selected[:3])
        self.assertEqual(["a", "b"], choose_warm_ags({"b": 3, "a": 3})[:2])


@unittest.skipUnless(os.getenv("DROPLET_TEST_REDIS_URL"), "Set DROPLET_TEST_REDIS_URL for real Redis coordination tests")
class RedisCoordinationTests(unittest.TestCase):
    def setUp(self):
        self.redis = Redis.from_url(os.environ["DROPLET_TEST_REDIS_URL"])
        self.addCleanup(self.redis.close)
        self.version = [uuid4().hex, 1]
        self.enterContext(patch("backend.cache.environment.cache_generation", lambda *_: self.version.copy()))
        self.identity = ["test", uuid4().hex]

    def read(self, loader, **kwargs):
        return cached_view(None, self.identity, loader, redis=self.redis, **kwargs)

    def test_concurrent_cold_requests_build_once(self):
        calls, lock, entered = [], Lock(), Event()
        def loader():
            with lock:
                calls.append(1)
            entered.set()
            time.sleep(.2)
            return {"result": 1}
        with ThreadPoolExecutor(max_workers=8) as pool:
            first = pool.submit(self.read, loader)
            self.assertTrue(entered.wait(2))
            others = [pool.submit(self.read, loader) for _ in range(7)]
            results = [first.result(), *[other.result() for other in others]]
        self.assertEqual(1, len(calls))
        self.assertEqual(7, sum(meta["status"] == "hit" for _, meta in results))

    def test_import_during_build_does_not_publish_old_version(self):
        def loader():
            self.version[1] += 1
            return "mixed"
        self.assertEqual("bypass", self.read(loader)[1]["status"])
        self.assertEqual("miss", self.read(lambda: "consistent")[1]["status"])
        self.assertEqual("consistent", self.read(lambda: self.fail("must hit"))[0])

    def test_expired_lease_cannot_publish_or_delete_successor(self):
        lock, key = "test:lease:" + uuid4().hex, "test:value:" + uuid4().hex
        self.redis.set(lock, "successor", px=1000)
        self.assertEqual(0, self.redis.eval(PUBLISH, 2, lock, key, "expired", 60, "wrong"))
        self.assertEqual(0, self.redis.eval(RELEASE, 1, lock, "expired"))
        self.assertEqual(b"successor", self.redis.get(lock))
        self.assertIsNone(self.redis.get(key))
        self.redis.delete(lock)

    def test_refresh_ahead_rebuilds_but_ordinary_readers_keep_valid_snapshot(self):
        now = datetime.now(UTC)
        self.read(lambda: "old", now=now, expires_at=lambda _: now + timedelta(minutes=2))
        self.assertEqual("old", self.read(lambda: self.fail("still valid"))[0])
        self.assertEqual("miss", self.read(lambda: "new", refresh_ahead=timedelta(minutes=3))[1]["status"])
        self.assertEqual("new", self.read(lambda: self.fail("must hit"))[0])

    def test_wait_is_bounded_and_fallback_cannot_overwrite_builder(self):
        def hold_lease():
            # Replace our lease while loader runs, simulating lease expiration.
            versions = [API_VERSION, VIEW_VERSION, INTERPRETATION_VERSION, self.version]
            key = "droplet:environment:" + digest([versions, ["public"], self.identity]) + ":building"
            self.redis.set(key, "successor", px=1000)
            return "expired"
        self.assertEqual("bypass", self.read(hold_lease)[1]["status"])
        result, meta = self.read(lambda: "fallback", wait_seconds=0)
        self.assertEqual(("fallback", "bypass"), (result, meta["status"]))
        result, meta = self.read(lambda: self.fail("warmer must skip"), refresh_ahead=timedelta(minutes=3))
        self.assertIsNone(result)
        self.assertEqual("busy", meta["status"])

    def test_failed_loader_releases_lease_without_caching_failure(self):
        def fail():
            raise ValueError("source read failed")
        with self.assertRaises(ValueError):
            self.read(fail)
        self.assertEqual("miss", self.read(lambda: "recovered")[1]["status"])
