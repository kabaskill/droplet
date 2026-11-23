"""Recorded source samples; transformed edge cases never enter the application DB."""
import copy
import json
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace


from backend.models.environment import DischargeRevision, TemperatureRevision
from backend.services.weather_expansion import parse_discharge, parse_temperature
from backend.services.water_sources import parse_water_station
from backend.tests.test_water_observations import WaterDatabaseCase

FIXTURES = Path(__file__).parent / 'fixtures' / 'weather'
NOW = datetime(2026, 10, 29, 22, tzinfo=UTC)
STATIONS = json.loads((FIXTURES / 'pegelonline.json').read_text())
PASSAU = next(s for s in STATIONS if s['longname'] == 'PASSAU DONAU')
HOFKIRCHEN = next(s for s in STATIONS if s['longname'] == 'HOFKIRCHEN')
METADATA = json.loads((FIXTURES / 'dwd-station.json').read_text())
STATION = SimpleNamespace(station_id=METADATA['id'], **{k:v for k,v in METADATA.items() if k != 'id'})
TEMPERATURE = (FIXTURES / 'dwd-temperature.txt').read_text()


class WeatherExpansionTests(WaterDatabaseCase):
    def temperatures(self, text=TEMPERATURE):
        return parse_temperature(text, STATION, 'bavaria', NOW)

    @contextmanager
    def sessions(self):
        try:
            yield self.session
            self.session.commit()
        except Exception:
            self.session.rollback()
            raise

    def test_recorded_discharge_uses_own_unit_timestamp_and_source(self):
        row = parse_discharge('bavaria', HOFKIRCHEN, NOW)
        self.assertEqual(296, row['value'])
        self.assertEqual(datetime(2026,10,29,20,45,tzinfo=UTC), row['observed_at'])
        self.assertIn('/Q.json', row['source_url'])
        with self.assertRaises(ValueError):
            parse_discharge('bavaria', PASSAU, NOW)

    def test_invalid_discharge_does_not_remove_gauge_level(self):
        for value in (None, True, float('nan'), float('inf'), -1):
            station = copy.deepcopy(HOFKIRCHEN)
            next(t for t in station['timeseries'] if t['shortname']=='Q')['currentMeasurement']['value'] = value
            with self.assertRaises((ValueError, TypeError)):
                parse_discharge('bavaria', station, NOW)
            self.assertEqual(194, parse_water_station('bavaria', station, NOW)['level_cm'])


    def test_recorded_temperature_is_hourly_utc_provisional_and_bounded(self):
        rows = self.temperatures()
        self.assertEqual(48, len(rows))
        self.assertEqual(8.5, rows[-1]['value'])
        self.assertEqual(datetime(2026,10,28,23,tzinfo=UTC), rows[-1]['observed_at'])
        self.assertEqual('provisional', rows[-1]['_evidence']['quality'])
        self.assertEqual('1', rows[-1]['_evidence']['flags']['QN_9'])

    def test_temperature_zero_negative_missing_and_conflicting_hours(self):
        header = 'STATIONS_ID;MESS_DATUM;QN_9;TT_TU;RF_TU;eor\n'
        raw = header + '5856;2026102900;1;0;-999;eor\n5856;2026102901;1;-2;-999;eor\n5856;2026102902;1;-999;90;eor'
        self.assertEqual([0, -2], [r['value'] for r in self.temperatures(raw)])
        raw += '\n5856;2026102901;1;3;90;eor\n5856;2026102901;1;-2;90;eor'
        self.assertEqual([0], [r['value'] for r in self.temperatures(raw)])

    def test_temperature_does_not_require_humidity_or_accept_future_rows(self):
        raw = 'STATIONS_ID;MESS_DATUM;QN_9;TT_TU;eor\n5856;2026102901;1;4;eor\n5856;2026103101;1;20;eor'
        self.assertEqual([4], [r['value'] for r in self.temperatures(raw)])

    def test_city_scalar_revisions_keep_zero_corrections_and_latest_timestamp(self):
        from backend.repositories.weather_expansion import record_scalar, latest_points
        for family, row, model, product in [
            ('temperature', self.temperatures()[-1], TemperatureRevision, 'dwd.hourly_temperature'),
            ('discharge', parse_discharge('catalogue', HOFKIRCHEN, NOW), DischargeRevision, 'pegelonline.q'),
        ]:
            row['value'] = 0
            first = record_scalar(self.session, family, row, None, NOW)
            self.assertEqual(first.id, record_scalar(self.session, family, row, None, NOW).id)
            row['value'] = 1
            correction = record_scalar(self.session, family, row, None, NOW)
            self.assertEqual(first.id, correction.supersedes)
            points = latest_points(self.session, model, product)
            self.assertEqual(1, len(points))
            self.assertEqual(correction.id, points[0][1].id)
