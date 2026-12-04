import json
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

import httpx

from backend.platform.adapters import Dwd, Pegelonline, ProviderClient, Uba, dwd_samples
from backend.platform.sync import plan
from backend.tests.test_water_observations import gauge

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2025, 9, 1, 9, tzinfo=UTC)


class AdapterTests(unittest.TestCase):
    def test_fixed_cet_and_zero_pollutant(self):
        fixture = json.loads((FIXTURES / "air/official-example.json").read_text())
        station_data = json.loads((FIXTURES / "air/stations.json").read_text())
        fixture["data"]["866"]["2025-09-01 08:00:00"][-1][1] = 0
        response = Mock()
        response.json.side_effect = [station_data, fixture]
        adapter = Uba()
        stations = [station for station in adapter.stations(response, NOW) if station.provider_id == "866"]
        batch = adapter.fetch(response, "uba.airquality.v4", stations, NOW - timedelta(hours=3), NOW)
        point = next(item for item in batch.samples["866"] if item.metric == "pm25")
        self.assertEqual(0, point.value)
        self.assertEqual(datetime(2025, 9, 1, 7, tzinfo=UTC), point.start)
        self.assertEqual(datetime(2025, 9, 1, 8, tzinfo=UTC), point.end)
        self.assertEqual(0, batch.rejected)

    def test_hourly_rain_distinguishes_zero_conflicting_duplicates_and_gaps(self):
        source = [{"STATIONS_ID": "1", "MESS_DATUM": (NOW + timedelta(hours=i)).strftime("%Y%m%d%H"),
                   "R1": "0", "QN_8": "3"} for i in range(24)]
        start, end = NOW - timedelta(hours=1), NOW + timedelta(hours=23)
        args = ("00001", "precipitation", "https://example.test", start, end, "provisional", "archive")
        points, rejected = dwd_samples(source, *args)
        self.assertEqual(25, len(points))
        self.assertEqual(0, points[-1].value)
        self.assertEqual("rolling_24h", points[-1].resolution)
        self.assertEqual(0, rejected)
        points, rejected = dwd_samples(source + [source[4] | {"R1": "8"}], *args)
        self.assertEqual(1, rejected)
        self.assertEqual(23, len(points))
        self.assertTrue(all(point.resolution == "hourly" for point in points))
        points, _ = dwd_samples(source[:4] + [source[4] | {"R1": "-999"}] + source[5:], *args)
        missing = next(point for point in points if point.end == NOW + timedelta(hours=4))
        self.assertIsNone(missing.value)
        self.assertEqual("withdrawn", missing.quality)
        self.assertEqual(-999, missing.flags["missingCode"])
        self.assertIsNone(next(point for point in points if point.resolution == "rolling_24h").value)

    def test_gauge_datum_respects_effective_date(self):
        stamp = datetime(2026, 9, 16, 12, tzinfo=UTC)
        item = gauge(value=0, timestamp=stamp)
        older = stamp - timedelta(hours=6)
        item["timeseries"][0]["gaugeZero"]["validFrom"] = "2026-09-16T09:00:00+02:00"
        adapter = Pegelonline()
        http = Mock()
        http.json.side_effect = [[item], [
            {"timestamp": older.isoformat(), "value": -2},
            {"timestamp": stamp.isoformat(), "value": 0},
        ]]
        station, = adapter.stations(http, stamp)
        batch = adapter.fetch(http, "pegelonline.w", [station], older - timedelta(hours=1), stamp)
        old, new = batch.samples[station.provider_id]
        self.assertIsNone(old.metadata["gaugeZero"])
        self.assertEqual(286.439, new.metadata["gaugeZero"]["value"])
        self.assertEqual(0, new.value)
        self.assertEqual(-2, old.value)

    @patch("backend.platform.adapters.time.sleep")
    def test_provider_retries_after_rate_limit(self, sleep):
        codes = iter([429, 200])
        transport = httpx.MockTransport(lambda request: httpx.Response(
            next(codes), json={"ok": True}, headers={"Retry-After": "2"}, request=request
        ))
        with httpx.Client(transport=transport) as http:
            self.assertEqual({"ok": True}, ProviderClient(http).json("https://example.test"))
        sleep.assert_called_once_with(2)

    def test_backfill_skips_committed_windows_and_sync_recovers_failed_start(self):
        adapter = Dwd()
        station = Mock(provider_id="00001", active=True, datasets={"dwd.hourly_temperature": ("temperature",)})
        key = ("dwd:00001", "dwd.hourly_temperature")
        start = NOW - timedelta(days=6)
        seen = {"backfill": True, "status": "observed", "start_at": start, "end_at": NOW}
        self.assertEqual([], list(plan("dwd", adapter, [station], {key: [seen]}, {},
                                      start, NOW, start, True)))
        earlier = start - timedelta(days=8)
        failed = {"backfill": False, "status": "failed", "start_at": earlier, "end_at": start}
        batch, = plan("dwd", adapter, [station], {key: [failed]}, {key: start},
                      start, NOW, earlier, False)
        self.assertEqual((earlier, NOW), batch[2:4])

    def test_air_sync_shares_daily_fetches_and_fetches_newest_first(self):
        adapter = Uba()
        stations = [Mock(provider_id=str(i), active=True, datasets={'uba.airquality.v4': ()})
                    for i in range(2)]
        checkpoints = {('uba:0', 'uba.airquality.v4'): NOW,
                       ('uba:1', 'uba.airquality.v4'): NOW - timedelta(hours=2)}
        batches = list(plan('uba', adapter, stations, {}, checkpoints,
                            NOW - timedelta(days=3), NOW, NOW - timedelta(days=365), False))
        self.assertEqual(4, len(batches))
        self.assertEqual(NOW, batches[0][3])
        self.assertEqual({'0', '1'}, {station.provider_id for station in batches[0][1]})
        self.assertEqual(sorted([batch[3] for batch in batches], reverse=True),
                         [batch[3] for batch in batches])
