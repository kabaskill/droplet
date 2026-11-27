"""Evidence gates for condition, movement and historical claims."""
import unittest
from datetime import UTC, datetime, timedelta

from backend.platform.assessments import assess

NOW = datetime(2026, 11, 27, 12, tzinfo=UTC)


def point(stamp=NOW, value=10, **changes):
    return dict(id=int(stamp.timestamp()), station_id="test", metric_id="temperature", resolution="hourly",
                start_at=stamp-timedelta(hours=1), end_at=stamp, value=value, quality="provisional",
                revision=1, metadata={"stationLocation": {"latitude": 50, "longitude": 8}}, **changes)


class AssessmentTests(unittest.TestCase):
    def test_zero_change_and_actual_elapsed_time(self):
        previous = point(NOW-timedelta(hours=23.5), 0)
        result = assess(point(value=0), [previous], NOW)
        self.assertEqual(result["change"]["direction"], "unchanged")
        self.assertEqual(result["change"]["elapsed_hours"], 23.5)
        self.assertEqual(result["change"]["evidence"][0]["quality"], "provisional")
        self.assertEqual(result["history_status"], "insufficient")

    def test_stale_withdrawn_and_future_do_not_get_current_findings(self):
        for current, expected in ((point(NOW-timedelta(hours=37)), "stale"),
                                  (point(value=None) | {"quality": "withdrawn"}, "withdrawn"),
                                  (point(NOW+timedelta(minutes=6)), "future")):
            result = assess(current, [point(NOW-timedelta(days=1))], NOW)
            self.assertEqual(result["availability"], expected)
            self.assertIsNone(result["change"])
            self.assertIsNone(result["seasonal"])
            self.assertIsNone(result["record"])

    def test_freshness_boundary_and_expiry(self):
        current = point(NOW-timedelta(hours=36))
        self.assertEqual(assess(current, [], NOW)["availability"], "current")
        self.assertEqual(assess(current, [], NOW)["valid_until"], NOW+timedelta(microseconds=1))
        self.assertEqual(assess(current, [], NOW+timedelta(microseconds=1))["availability"], "stale")

    def test_changed_location_datum_or_unknown_datum_prevents_change(self):
        current = point() | {"metric_id": "water_level", "resolution": "instant", "start_at": NOW,
                             "metadata": {"gaugeZero": {"value": 1, "unit": "m"}}}
        before = current | {"id": 2, "start_at": NOW-timedelta(days=1), "end_at": NOW-timedelta(days=1), "value": 5}
        self.assertEqual(assess(current, [before], NOW)["change"]["delta"], 5)
        for metadata in ({}, {"gaugeZero": {"value": 2, "unit": "m"}},
                         {"gaugeZero": current["metadata"]["gaugeZero"], "stationLocation": {"latitude": 1}}):
            self.assertIsNone(assess(current, [before | {"metadata": metadata}], NOW)["change"])
        self.assertIsNone(assess(current | {"metadata": {}}, [before | {"metadata": {}}], NOW)["change"])

    def test_nearest_baseline_tie_uses_earlier_observation(self):
        earlier = point(NOW-timedelta(hours=24.5), 3)
        later = point(NOW-timedelta(hours=23.5), 9)
        self.assertEqual(assess(point(), [later, earlier], NOW)["change"]["delta"], 7)
        self.assertIsNone(assess(point(), [point(NOW-timedelta(hours=22))], NOW)["change"])

    def test_seasonal_requires_five_well_covered_prior_years(self):
        history = [point(datetime(year, 11, day, 12, tzinfo=UTC), day)
                   for year in range(2021, 2026) for day in range(1, 31)]
        self.assertIsNone(assess(point(), history[30:], NOW)["seasonal"])
        result = assess(point(value=-5), history, NOW)
        self.assertEqual(result["seasonal"]["classification"], "below")
        self.assertEqual(result["seasonal"]["years"], list(range(2021, 2026)))
        self.assertEqual(result["seasonal"]["samples"], 150)
        sparse = [p for p in history if p["end_at"].day <= 23]
        self.assertIsNone(assess(point(), sparse, NOW)["seasonal"])

    def test_record_needs_dense_two_year_history_and_strict_extreme(self):
        history = [point(NOW-timedelta(days=day), 5) for day in range(1, 731)]
        record = assess(point(value=0), history, NOW)["record"]
        self.assertEqual(record["kind"], "lowest")
        self.assertEqual(record["days"], 731)
        self.assertIsNone(assess(point(value=5), history, NOW)["record"])
        self.assertIsNone(assess(point(value=0), history[::2], NOW)["record"])

    def test_revision_is_part_of_evidence_and_withdrawals_are_excluded(self):
        before = point(NOW-timedelta(days=1), 8) | {"revision": 2}
        self.assertEqual(assess(point(), [before], NOW)["change"]["evidence"][0]["revision"], 2)
        self.assertIsNone(assess(point(), [before | {"quality": "withdrawn", "value": None}], NOW)["change"])

    def test_daily_weight_and_time_of_day_are_enforced(self):
        history = [point(datetime(year, 11, day, 12, tzinfo=UTC), day)
                   for year in range(2021, 2026) for day in range(1, 31)]
        duplicates = [p | {"id": p["id"]+1, "end_at": p["end_at"]+timedelta(minutes=10),
                           "start_at": p["start_at"]+timedelta(minutes=10), "value": 1000} for p in history]
        result = assess(point(), history+duplicates, NOW)
        self.assertEqual(150, result["seasonal"]["samples"])
        wrong_hour = [p | {"start_at": p["start_at"]-timedelta(hours=6),
                           "end_at": p["end_at"]-timedelta(hours=6)} for p in history]
        self.assertIsNone(assess(point(), wrong_hour, NOW)["seasonal"])

    def test_official_water_condition_is_separate_from_seasonality(self):
        current = point() | {"metric_id": "water_level", "metadata": {"condition": "low"}}
        result = assess(current, [], NOW)
        self.assertEqual("low", result["official_condition"])
        self.assertIsNone(result["seasonal"])
        self.assertIsNone(assess(current, [], NOW+timedelta(hours=3))["official_condition"])

    def test_weekly_change_is_independent_of_daily_change(self):
        previous = point(NOW-timedelta(hours=168.5), 20)
        result = assess(point(value=10), [previous], NOW)
        self.assertIsNone(result["change"])
        self.assertEqual(-10, result["week_change"]["delta"])
        self.assertEqual(168.5, result["week_change"]["elapsed_hours"])
        self.assertIsNone(assess(point(), [previous], NOW+timedelta(hours=37))["week_change"])
        moved = previous | {"metadata": {"stationLocation": {"latitude": 1}}}
        self.assertIsNone(assess(point(), [moved], NOW)["week_change"])
