"""Deterministic station selection cannot turn proximity into city-wide evidence."""

import unittest
from datetime import UTC, datetime, timedelta
from backend.repositories.discovery import evaluate_stations, rank_stations, snapshot_expiry, summarize_topics
from backend.services.place_import import normalize


def station(id, distance, *, current=True, inside=False, river="A", value=0):
    return dict(
        id=id,
        distanceKm=distance,
        inArea=inside,
        river=river,
        products=["water"],
        readings={
            "water": dict(
                value=value,
                observedAt="2026-10-30T10:00:00+00:00",
                status="current" if current else "stale",
            )
        },
    )


class DiscoveryTests(unittest.TestCase):
    def test_search_normalization(self):
        self.assertEqual(normalize("MÜNCHEN Straße"), "munchen strasse")

    def test_empty_never_has_a_representative(self):
        result = rank_stations([], "water")
        self.assertEqual(result["radiusKm"], 150)
        self.assertIsNone(result["highlightedId"])
        self.assertFalse(result["representative"])

    def test_radius_expands_only_when_needed(self):
        rows = [station(str(i), i * 20) for i in range(1, 5)]
        self.assertEqual(rank_stations(rows, "water")["radiusKm"], 100)
        self.assertEqual(
            rank_stations([station(str(i), i * 10) for i in range(1, 4)], "water")[
                "radiusKm"
            ],
            50,
        )

    def test_stale_nearest_cannot_outrank_current(self):
        result = rank_stations(
            [station("stale", 1, current=False), station("fresh", 60)], "water"
        )
        self.assertEqual(result["highlightedId"], "fresh")

    def test_same_river_hint_is_explicit_and_never_representative(self):
        rows = [
            station("local", 20, inside=True),
            station("same", 10),
            station("other", 1, river="B"),
        ]
        result = rank_stations(rows, "water")
        self.assertEqual(
            [s["id"] for s in result["stations"]], ["local", "same", "other"]
        )
        self.assertEqual(result["stations"][-1]["hydrology"], "unverified")
        self.assertFalse(result["representative"])
        self.assertTrue(
            all(s["readings"]["water"]["value"] == 0 for s in result["stations"])
        )

    def test_unknown_boundary_is_not_inside(self):
        self.assertEqual(
            rank_stations([station("x", 1, inside=None)], "water")["stations"][0][
                "relation"
            ],
            "unknown_boundary",
        )

    def test_staleness_recomputed_after_cache(self):
        rows = [station("x", 1)]
        evaluate_stations(rows, datetime(2026, 10, 30, 15, tzinfo=UTC))
        self.assertEqual(rows[0]["readings"]["water"]["status"], "stale")
        self.assertIsNone(rank_stations(rows, "water")["highlightedId"])

    def test_snapshot_expires_when_a_candidate_enters_or_leaves_the_current_window(self):
        now = datetime(2026, 10, 30, 12, tzinfo=UTC)
        current = station("near", 1)
        future = station("other", 10)
        future["readings"]["water"]["observedAt"] = (now + timedelta(minutes=7)).isoformat()
        self.assertEqual(snapshot_expiry([future], now), now + timedelta(minutes=2))
        self.assertEqual(snapshot_expiry([current, future], now), now + timedelta(microseconds=1))
        self.assertEqual(snapshot_expiry([], now), now + timedelta(minutes=10))

    def test_other_measurement_types_are_not_substituted(self):
        self.assertEqual(
            rank_stations([station("x", 1)], "temperature")["stations"], []
        )


    def test_overview_keeps_each_measurement_tied_to_a_station(self):
        gauge = station("gauge", 8, current=False, value=0)
        gauge["products"].append("discharge")
        gauge["readings"]["discharge"] = {"value": 12, "status": "stale"}
        air = {"id": "air", "distanceKm": 4, "inArea": False, "river": None,
               "products": ["air"], "readings": {"air": {"value": 1, "status": "current"}}}
        overview = summarize_topics([gauge, air], ("water", "discharge", "air", "temperature"))
        self.assertFalse(overview["representative"])
        self.assertEqual(["gauge", "air"], [row["id"] for row in overview["stations"]])
        self.assertEqual(0, overview["stations"][0]["readings"]["water"]["value"])
        self.assertEqual("gauge", overview["topics"]["water"]["primaryId"])
        self.assertEqual("gauge", overview["topics"]["discharge"]["primaryId"])
        self.assertEqual("air", overview["topics"]["air"]["primaryId"])
        self.assertIsNone(overview["topics"]["temperature"]["primaryId"])


class DiscoveryDeliveryTests(unittest.TestCase):
    def test_tiles_missing_and_range_delivery(self):
        import os
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from fastapi.testclient import TestClient
        from backend.api.app import create_app

        client = TestClient(create_app())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.pmtiles"
            with patch.dict(os.environ, {"GERMANY_PMTILES_PATH": str(path)}):
                self.assertEqual(
                    client.get("/api/discovery/basemap.pmtiles").status_code, 503
                )
                path.write_bytes(b"PMTiles" + bytes(range(128)))
                response = client.get(
                    "/api/discovery/basemap.pmtiles", headers={"Range": "bytes=0-6"}
                )
                self.assertEqual(response.status_code, 206)
                self.assertEqual(response.content, b"PMTiles")
                response.close()

    def test_broker_failure_does_not_fail_discovery(self):
        from unittest.mock import patch, MagicMock
        from kombu.exceptions import OperationalError
        from backend.services.discovery_ingestion import enqueue_station

        redis = MagicMock()
        redis.set.return_value = True
        with patch("backend.cache.environment.client", return_value=redis), patch(
            "backend.tasks.water.refresh_discovery_weather.delay",
            side_effect=OperationalError("unavailable"),
        ):
            enqueue_station("dwd:03379")
        redis.delete.assert_called_once_with("droplet:weather-request:dwd:03379")


class PlaceReleaseTests(unittest.TestCase):
    def test_wfs_request_time_and_feature_order_do_not_create_revisions(self):
        from backend.services.place_import import area_content_hash

        a = {
            "timeStamp": "yesterday",
            "features": [{"id": "b", "value": 1}, {"id": "a", "value": 2}],
        }
        b = {"timeStamp": "today", "features": list(reversed(a["features"]))}
        self.assertEqual(area_content_hash(a), area_content_hash(b))
        b["features"][0] = {"id": "a", "value": 3}
        self.assertNotEqual(area_content_hash(a), area_content_hash(b))
