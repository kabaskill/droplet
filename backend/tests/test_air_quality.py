"""Documented UBA example and modified edge cases; never runtime seed data."""
import copy
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from sqlalchemy import select, func
from backend.tests.test_water_observations import WaterDatabaseCase
from backend.models.environment import AirRevision, EvidenceRevision
from backend.services.air_quality import parse_stations, parse_observations, source_time
from backend.repositories.air_quality import record_air, air_readings, air_history
from backend.repositories.discovery import evaluate_stations, rank_stations

FIXTURES = Path(__file__).parent / "fixtures" / "air"
NOW = datetime(2025, 9, 1, 9, tzinfo=UTC)
SAMPLE = json.loads((FIXTURES / "official-example.json").read_text())


class AirQualityTests(WaterDatabaseCase):
    def stations(self):
        return parse_stations(json.loads((FIXTURES / "stations.json").read_text()), NOW)

    def rows(self, payload=None):
        return parse_observations(payload or SAMPLE, self.stations(), NOW)

    def test_official_example_preserves_hour_units_and_assessment(self):
        rows, rejected = self.rows()
        self.assertEqual(4, len(rows))
        self.assertFalse(rejected)
        self.assertEqual(datetime(2025,9,1,8,tzinfo=UTC), rows[0]["end"])
        self.assertEqual(3600, (rows[0]["end"] - rows[0]["start"]).total_seconds())
        self.assertEqual("provisional", rows[0]["quality"])
        self.assertEqual(1, rows[0]["index"])
        self.assertEqual("O3", rows[0]["pollutant"])

    def test_json_cet_is_fixed_even_in_summer_and_dst_transition(self):
        self.assertEqual(11, source_time("2026-07-01 12:00:00").hour)
        self.assertEqual(1, source_time("2026-10-25 02:00:00").hour)

    def test_midnight_hour_from_darmstadt(self):
        start = "2026-05-24 23:00:00"
        end = "2026-05-24 24:00:00"
        payload = {"data": {"629": {start: [end, 1, 1, [5, 10, 1]]}}}
        rows, rejected = parse_observations(
            payload, {"629": {"id": "629"}}, datetime(2026, 5, 25, tzinfo=UTC)
        )
        self.assertEqual([], rejected)
        row, = rows
        self.assertEqual(datetime(2026, 5, 24, 22, tzinfo=UTC), row["start"])
        self.assertEqual(datetime(2026, 5, 24, 23, tzinfo=UTC), row["end"])
        self.assertEqual(("NO2", 10), (row["pollutant"], row["value"]))

    def test_end_of_day_is_equivalent_to_next_midnight(self):
        for end, following in [
            ("2024-02-29 24:00:00", "2024-03-01 00:00:00"),
            ("2026-12-31 24:00:00", "2027-01-01 00:00:00"),
        ]:
            with self.subTest(end=end):
                self.assertEqual(source_time(following), source_time(end))
        for invalid in ["2026-05-24 24:01:00", "2026-05-24 24:00:01", "2026-02-30 24:00:00"]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                source_time(invalid)

    def test_zero_survives_and_invalid_component_does_not_erase_others(self):
        payload = copy.deepcopy(SAMPLE)
        values = payload["data"]["866"]["2025-09-01 08:00:00"]
        values[3][1] = 0
        values[4][1] = None
        values[2] = 1
        rows, rejected = self.rows(payload)
        self.assertEqual(3, len(rows))
        self.assertEqual(0, rows[0]["value"])
        self.assertTrue(rows[0]["incomplete"])
        self.assertEqual(["uba_invalid_component"], rejected)
        for bad in (True, float("nan"), float("inf"), -1):
            values[3][1] = bad
            self.assertEqual(2, len(self.rows(payload)[0]))

    def test_duplicate_component_or_non_hourly_window_rejected(self):
        payload = copy.deepcopy(SAMPLE)
        values = payload["data"]["866"]["2025-09-01 08:00:00"]
        values.append(values[3])
        self.assertFalse(self.rows(payload)[0])
        values.pop()
        values[0] = "2025-09-01 10:00:00"
        self.assertFalse(self.rows(payload)[0])

    def test_idempotence_corrections_and_history(self):
        row = self.rows()[0][0]
        first = record_air(self.session, row, None, NOW)
        self.assertEqual(first.id, record_air(self.session, row, None, NOW).id)
        corrected = record_air(self.session, dict(row, value=0), None, NOW + timedelta(minutes=10))
        self.assertEqual(first.id, corrected.supersedes)
        self.assertEqual(2, self.session.scalar(select(func.count()).select_from(AirRevision)))
        reading = air_readings(self.session, NOW)["uba:866"]
        self.assertEqual(0, reading["pollutants"]["O3"]["value"])
        self.assertEqual(1, len(air_history(self.session, "uba:866", NOW)))

    def test_station_setting_change_versions_series(self):
        row = self.rows()[0][0]
        first = record_air(self.session, row, None, NOW)
        changed = copy.deepcopy(row)
        changed["station"]["stationType"] = "traffic"
        second = record_air(self.session, changed, None, NOW + timedelta(minutes=1))
        self.assertNotEqual(first.series_id, second.series_id)

    def test_per_pollutant_time_and_staleness(self):
        rows = self.rows()[0]
        for row in rows:
            record_air(self.session, row, None, NOW)
        later = dict(rows[0], start=rows[0]["start"]+timedelta(hours=4),
                     end=rows[0]["end"]+timedelta(hours=4), index=3)
        record_air(self.session, later, None, NOW+timedelta(hours=4))
        reading = air_readings(self.session, NOW+timedelta(hours=4))["uba:866"]
        self.assertEqual(3, reading["value"])
        station = dict(readings={"air": reading})
        evaluate_stations([station], NOW+timedelta(hours=4))
        self.assertEqual("current", reading["status"])
        self.assertEqual("stale", reading["pollutants"]["PM10"]["status"])

    def test_local_background_selection_is_not_city_representativeness(self):
        def station(id, distance, kind, inside=False, status="current"):
            return dict(id=id, distanceKm=distance, inArea=inside, river=None,
                products=["air"], readings={"air":{"status":status}},
                metadata={"stationType":kind})
        rows = [station("traffic",1,"traffic"),station("background",10,"background"),
                station("remote",100,"background"),station("old",0,"background",status="stale")]
        result = rank_stations(rows,"air")
        self.assertEqual("background",result["highlightedId"])
        self.assertFalse(result["representative"])
        rows[0]["inArea"] = True
        self.assertEqual("traffic",rank_stations(rows,"air")["highlightedId"])

    def test_failed_fetch_keeps_history_and_records_failure(self):
        from contextlib import contextmanager
        from unittest.mock import patch
        from requests import HTTPError
        from backend.services.air_quality import refresh_air, PRODUCT
        from backend.models.environment import IngestionRun
        from backend.repositories.air_quality import air_source_status
        row = self.rows()[0][0]
        record_air(self.session, row, None, NOW)
        self.session.commit()

        @contextmanager
        def sessions():
            try:
                yield self.session
                self.session.commit()
            except Exception:
                self.session.rollback()
                raise

        with patch("backend.models.database.session_scope", sessions), \
             patch("backend.services.air_quality.fetch_json", side_effect=HTTPError("upstream unavailable")):
            with self.assertRaises(HTTPError):
                refresh_air()
        self.assertEqual(1, len(air_history(self.session, "uba:866", NOW)))
        self.assertEqual("failed", air_source_status(self.session)["status"])
        self.assertIsNone(air_source_status(self.session)["lastSuccess"])
        self.assertEqual(PRODUCT, self.session.scalars(select(IngestionRun)).first().product)

    def test_air_cache_invalidation_does_not_mark_source_success(self):
        from backend.repositories.environment import cache_generation, invalidate
        from backend.repositories.air_quality import air_source_status
        identity = ["nearby", "example"]
        before = cache_generation(self.session, identity)
        invalidate(self.session, families=("air",))
        self.session.flush()
        self.assertNotEqual(before, cache_generation(self.session, identity))
        self.assertEqual("not_imported", air_source_status(self.session)["status"])

    def test_withdrawn_component_is_not_resurrected_by_old_revision(self):
        for row in self.rows()[0]:
            record_air(self.session, row, None, NOW)
        updated = copy.deepcopy(SAMPLE)
        updated["data"]["866"]["2025-09-01 08:00:00"].pop()
        updated["data"]["866"]["2025-09-01 08:00:00"][2] = 1
        for row in self.rows(updated)[0]:
            record_air(self.session, row, None, NOW + timedelta(minutes=10))
        self.assertNotIn("PM2.5", air_readings(self.session, NOW)["uba:866"]["pollutants"])
        self.assertEqual(3, len(air_history(self.session, "uba:866", NOW)))
