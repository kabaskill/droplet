import unittest
from datetime import UTC, datetime, timedelta

from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session

from backend.models.water import WaterObservation
from backend.models.water_migrations import migrate_water_schema, versions
from backend.repositories.water import (
    persist_observations,
)
from backend.services import environmental_sources as sources
from backend.services.water_sources import (
    parse_rainfall_product,
    parse_water_station,
)

NOW = datetime(2026, 9, 16, 12, tzinfo=UTC)
STATION_ID = "9f12c405-35ac-4d90-9b7b-023be355867e"


def gauge(value=394, timestamp=NOW):
    return {
        "uuid": STATION_ID,
        "shortname": "PASSAU DONAU",
        "longname": "Passau Donau",
        "latitude": 48.576133,
        "longitude": 13.459076,
        "water": {"shortname": "DONAU", "longname": "Danube"},
        "timeseries": [
            {
                "shortname": "W",
                "unit": "cm",
                "currentMeasurement": {
                    "value": value,
                    "timestamp": timestamp.isoformat(),
                    "stateMnwMhw": "low",
                },
                "gaugeZero": {
                    "value": 286.439,
                    "unit": "m. ü. NHN",
                    "validFrom": "2019-11-01",
                },
                "characteristicValues": [
                    {
                        "shortname": "MNW",
                        "value": 404,
                        "unit": "cm",
                        "timespanStart": "2006-11-01",
                        "timespanEnd": "2015-10-31",
                    }
                ],
            }
        ],
    }


def water(value=394, timestamp=NOW, **changes):
    row = parse_water_station("bavaria", gauge(value, timestamp), NOW)
    return {**row, **changes}


def rain(value=0, end=NOW, **changes):
    return {
        "region_id": "bavaria",
        "station_id": "01234",
        "station_name": "Nearby station",
        "latitude": 48.57,
        "longitude": 13.46,
        "total_mm": value,
        "window_start": end - timedelta(hours=24),
        "window_end": end,
        "received_at": NOW,
        "source_url": sources.DWD_PRECIPITATION_PRODUCT_URL.format(station_id="01234"),
        **changes,
    }


def rain_text(values=None):
    values = {hour: 0 for hour in range(24)} if values is None else values
    return "STATIONS_ID;MESS_DATUM;QN_8;R1;eor\n" + "\n".join(
        f"1234;{(NOW - timedelta(hours=hour)).strftime('%Y%m%d%H')};1;{value};eor"
        for hour, value in values.items()
    )


class WaterSourceTest(unittest.TestCase):
    def test_low_gauge_keeps_centimeters_and_reference_provenance(self):
        row = water()
        self.assertEqual(394, row["level_cm"])
        self.assertEqual("low", row["condition"])
        self.assertEqual(404, row["references"][0]["value"])
        self.assertEqual("2015-10-31", row["references"][0]["timespanEnd"])
        self.assertEqual(STATION_ID, row["station_id"])

    def test_zero_and_negative_gauge_heights_are_not_missing(self):
        for value in (0, -12):
            with self.subTest(value=value):
                self.assertEqual(value, water(value)["level_cm"])

    def test_missing_nonfinite_and_boolean_measurements_are_rejected(self):
        for value in (None, True, "NaN", float("inf")):
            with self.subTest(value=value), self.assertRaises((ValueError, TypeError)):
                water(value)

    def test_invalid_unit_or_timestamp_is_rejected(self):
        for field, value in (
            ("unit", "m"),
            ("timestamp", "2026-09-16T12:00:00"),
            ("timestamp", (NOW + timedelta(hours=1)).isoformat()),
        ):
            payload = gauge()
            series = payload["timeseries"][0]
            (series if field == "unit" else series["currentMeasurement"])[field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                parse_water_station("bavaria", payload, NOW)

    def test_source_malfunction_is_not_a_valid_observation(self):
        payload = gauge()
        payload["timeseries"][0]["currentMeasurement"]["stateMnwMhw"] = "commented"
        with self.assertRaises(ValueError):
            parse_water_station("bavaria", payload, NOW)

    def test_unknown_source_condition_stays_unknown(self):
        payload = gauge()
        payload["timeseries"][0]["currentMeasurement"].pop("stateMnwMhw")
        self.assertEqual(
            "unknown", parse_water_station("bavaria", payload, NOW)["condition"]
        )


    def test_complete_zero_rain_is_a_valid_day(self):
        start, end, value = parse_rainfall_product(rain_text(), "01234", NOW)
        self.assertEqual(NOW - timedelta(hours=24), start)
        self.assertEqual(NOW, end)
        self.assertEqual(0, value)

    def test_partial_invalid_or_missing_latest_rain_is_not_a_full_day(self):
        for invalid in (None, -999, -0.1, "NaN"):
            values = {hour: 1 for hour in range(25)}
            if invalid is None:
                del values[5]
            else:
                values[0] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                parse_rainfall_product(rain_text(values), "01234", NOW)

    def test_rain_window_excludes_the_25th_hour_and_other_stations(self):
        values = {hour: 1 for hour in range(24)}
        values[24] = 100
        raw = rain_text(values) + "\n9999;2026091612;1;200;eor"
        self.assertEqual(24, parse_rainfall_product(raw, "01234", NOW)[2])

    def test_conflicting_duplicate_rain_hour_is_not_counted_twice(self):
        raw = rain_text() + "\n1234;2026091612;1;2;eor"
        with self.assertRaises(ValueError):
            parse_rainfall_product(raw, "01234", NOW)


class WaterDatabaseCase(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        migrate_water_schema(self.engine)
        self.session = Session(self.engine)

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def persist(self, waters=(), rains=()):
        persist_observations(
            self.session, {"water": list(waters), "rainfall": list(rains)}, NOW
        )
        self.session.commit()


class WaterPersistenceTest(WaterDatabaseCase):
    def test_migration_is_idempotent_and_preserves_legacy_data(self):
        with self.engine.begin() as conn:
            conn.execute(
                text("CREATE TABLE reservoir_snapshots (id INTEGER, water_level FLOAT)")
            )
            conn.execute(text("INSERT INTO reservoir_snapshots VALUES (1, 0)"))
        migrate_water_schema(self.engine)
        with self.engine.connect() as conn:
            self.assertEqual(4, conn.scalar(select(func.count()).select_from(versions)))
            self.assertEqual(
                1, conn.scalar(text("SELECT count(*) FROM reservoir_snapshots"))
            )
        self.assertEqual(
            0, self.session.scalar(select(func.count()).select_from(WaterObservation))
        )


if __name__ == "__main__":
    unittest.main()
