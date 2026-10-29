"""Recorded source samples; transformed edge cases never enter the application DB."""
import copy
import json
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

from sqlalchemy import func, select

from backend.models.environment import DischargeRevision, EvidenceRevision, GaugeCoverage, SourceCheck, TemperatureRevision
from backend.repositories.environment import generation
from backend.repositories.water import persist_observations
from backend.repositories.weather_expansion import expanded_history, gauge_history, gauge_options, gauge_payload, persist_expansion, region_temperature
from backend.services.environment_ingestion import ingest_product
from backend.services.environment_views import evaluate_overview, load_overview
from backend.services.weather_expansion import nearby_gauges, parse_discharge, parse_temperature
from backend.services.water_catalog import TARGETS
from backend.services.water_sources import parse_water_station
from backend.tests.test_water_observations import WaterDatabaseCase, rain
from backend.tests.test_environment_foundation import MemoryCache
from backend.cache.environment import cached_view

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

    def test_zero_discharge_is_present_and_idempotent_with_corrections(self):
        station = copy.deepcopy(HOFKIRCHEN)
        q = next(t for t in station['timeseries'] if t['shortname']=='Q')
        for value in (0, 0, 1):
            q['currentMeasurement']['value'] = value
            row = parse_discharge('bavaria', station, NOW)
            persist_expansion(self.session, {'discharge':[row]}, 'water', NOW, None)
            self.session.commit()
        self.assertEqual(2, self.session.scalar(select(func.count()).select_from(DischargeRevision)))
        self.assertEqual(2, max(r.revision_number for r in self.session.scalars(select(EvidenceRevision))))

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

    def test_nearby_coverage_requires_same_river_and_radius(self):
        options = nearby_gauges(STATIONS, 'bavaria', TARGETS['bavaria'], NOW)
        self.assertEqual(2, len(options))
        self.assertEqual([], nearby_gauges(STATIONS, 'hesse', TARGETS['hesse'], NOW))
        self.assertEqual([], nearby_gauges(STATIONS, 'thuringia', TARGETS['thuringia'], NOW))

    def test_expanded_gauge_view_history_and_cache_generation(self):
        water = parse_water_station('bavaria', HOFKIRCHEN, NOW)
        q = parse_discharge('bavaria', HOFKIRCHEN, NOW)
        before = generation(self.session)
        # The ingestion transaction owns cache invalidation for all extra points.
        batch = {'water':[], 'rainfall':[], 'gauges':[water], 'discharge':[q], 'failures':{}}
        ingest_product('water', self.engine, self.sessions, lambda **kw:batch, NOW)
        self.assertNotEqual(before, generation(self.session))
        self.assertEqual(1, self.session.scalar(select(func.count()).select_from(GaugeCoverage)))
        view = gauge_payload(self.session, 'pegelonline:'+water['station_id'], NOW)
        self.assertEqual(194, view['water']['levelCm'])
        self.assertEqual(296, view['discharge']['value'])
        self.assertEqual(1, len(gauge_options(self.session, 'bavaria', NOW)))
        history = gauge_history(self.session, 'pegelonline:'+water['station_id'], NOW-timedelta(days=1), NOW, 'hour')
        self.assertEqual(1, len(history['water']))
        self.assertEqual(1, len(history['discharge']))

    def test_temperature_failure_preserves_weather_and_water_and_success_clock(self):
        water = parse_water_station('bavaria', PASSAU, NOW)
        persist_observations(self.session, {'water':[water], 'rainfall':[rain(end=NOW, received_at=NOW)]}, NOW)
        self.session.commit()
        batch = {'water':[], 'rainfall':[], 'temperature':self.temperatures(), 'failures':{}}
        ingest_product('temperature', self.engine, self.sessions, lambda **kw:batch, NOW)
        def fail(**kw):
            raise TimeoutError('upstream')
        ingest_product('temperature', self.engine, self.sessions, fail, NOW+timedelta(minutes=10))
        check = self.session.get(SourceCheck, ('dwd.hourly_temperature', 'bavaria'))
        self.assertEqual(NOW.replace(tzinfo=None), check.last_success)
        view = evaluate_overview(load_overview(self.session, 'bavaria', NOW), NOW, {})
        self.assertEqual(3, len(view['overviewFindings']))
        self.assertEqual(0, view['rainfall']['totalMm'])
        self.assertEqual(8.5, view['temperature']['value'])
        self.assertTrue(any(n['code']=='source.update_failed' and n['params']['topic']=='temperature' for n in view['notices']))
        later = evaluate_overview(load_overview(self.session, 'bavaria', NOW), NOW+timedelta(hours=14), {})
        self.assertFalse(any(f['code']=='weather.temperature' for f in later['overviewFindings']))

    def test_temperature_revision_and_history_preserve_series_and_last_bucket(self):
        rows = self.temperatures()
        persist_expansion(self.session, {'temperature':rows}, 'temperature', NOW, None)
        self.session.commit()
        corrected = copy.deepcopy(rows[-1]); corrected['value'] = 9
        persist_expansion(self.session, {'temperature':[corrected]}, 'temperature', NOW, None)
        self.session.commit()
        self.assertEqual(49, self.session.scalar(select(func.count()).select_from(TemperatureRevision)))
        self.assertEqual(9, region_temperature(self.session, 'bavaria', NOW)['value'])
        history = expanded_history(self.session, 'bavaria', NOW-timedelta(days=3), NOW, 'day')
        self.assertEqual(9, history['temperature'][-1]['value'])
        self.assertEqual(2, len(history['temperature']))

    def test_temperature_correction_invalidates_overview_but_preserves_gauge_cache(self):
        batch = {'water':[], 'rainfall':[], 'temperature':self.temperatures(), 'failures':{}}
        ingest_product('temperature', self.engine, self.sessions, lambda **kw:batch, NOW)
        cache = MemoryCache()
        for identity in (['gauge', 'test'], ['overview', 'bavaria']):
            cached_view(self.session, identity, lambda: 1, redis=cache, now=NOW)
        changed = copy.deepcopy(batch); changed['temperature'][-1]['value'] = 9
        ingest_product('temperature', self.engine, self.sessions, lambda **kw:changed, NOW)
        self.assertEqual('hit', cached_view(self.session, ['gauge', 'test'], lambda: 2, redis=cache, now=NOW)[1]['status'])
        self.assertEqual('miss', cached_view(self.session, ['overview', 'bavaria'], lambda: 2, redis=cache, now=NOW)[1]['status'])

    def test_far_temperature_station_is_rejected_before_persistence(self):
        row = self.temperatures()[-1]; row['latitude'] = 55
        counts = persist_expansion(self.session, {'temperature':[row]}, 'temperature', NOW, None)
        self.assertEqual(1, counts['rejected'])
        self.assertEqual(0, self.session.scalar(select(func.count()).select_from(TemperatureRevision)))

    def test_temperature_station_change_retains_distinct_history(self):
        row = self.temperatures()[-1]
        persist_expansion(self.session, {'temperature':[row]}, 'temperature', NOW, None)
        self.session.commit()
        moved = copy.deepcopy(row)
        moved.update(station_id='99999', station_name='Test-only replacement', observed_at=row['observed_at']+timedelta(hours=1))
        persist_expansion(self.session, {'temperature':[moved]}, 'temperature', NOW, None)
        self.session.commit()
        history = expanded_history(self.session, 'bavaria', NOW-timedelta(days=3), NOW, 'hour')
        self.assertEqual(2, len(history['temperature']))
        self.assertEqual(2, len({p['seriesId'] for p in history['temperature']}))
        self.assertEqual('99999', region_temperature(self.session, 'bavaria', NOW)['station']['id'])

    def test_low_high_and_stale_findings_require_current_reference_evidence(self):
        for value, code in ((390, 'MNW'), (900, 'MHW')):
            station = copy.deepcopy(PASSAU)
            next(t for t in station['timeseries'] if t['shortname']=='W')['currentMeasurement']['value'] = value
            row = parse_water_station('bavaria', station, NOW)
            persist_observations(self.session, {'water':[row], 'rainfall':[]}, NOW)
            self.session.commit()
            view = evaluate_overview(load_overview(self.session, 'bavaria', NOW), NOW, {})
            finding = view['overviewFindings'][0]
            self.assertEqual(code, finding['params']['referenceCode'])
            self.assertTrue(finding['params']['periodStart'])
            stale = evaluate_overview(view, NOW+timedelta(hours=3), {})
            self.assertEqual([], stale['overviewFindings'])
            self.assertEqual('stale', stale['water']['status'])
