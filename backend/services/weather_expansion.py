"""Bounded, observed PEGELONLINE Q and DWD TT_TU adapters. No model fallback."""
from datetime import timedelta


from backend.services import environmental_sources as sources
from backend.services.water_sources import finite_number, observation_time, parse_water_station


def parse_discharge(region_id, station, now):
    # Reuse validated gauge metadata, but never its W timestamp or quality for Q.
    water = parse_water_station(region_id, station, now)
    series = next((s for s in station.get('timeseries', []) if s.get('shortname') == 'Q'), None)
    if not series or series.get('unit') != 'm³/s':
        raise ValueError('discharge_unavailable')
    reading = series.get('currentMeasurement') or {}
    if any(reading.get(key) == 'commented' for key in ('stateMnwMhw', 'stateNswHsw')):
        raise ValueError('discharge_commented')
    value = finite_number(reading.get('value'))
    if value < 0:
        raise ValueError('negative_discharge')
    return {key: water[key] for key in ('region_id', 'station_id', 'station_name', 'latitude', 'longitude', 'water_body')} | {
        'observed_at': observation_time(reading.get('timestamp'), now), 'received_at': now,
        'value': value, 'source_url': water['source_url'].replace('/W.json', '/Q.json'),
        '_evidence': {'quality': 'unknown', 'flags': {key: reading.get(key) for key in ('stateMnwMhw', 'stateNswHsw')},
                      'original': {'station': station}, 'basis': 'source_record'},
    }


def parse_temperature(raw_text, station, region_id, now):
    """Keep the last 48 hours, rechecking corrections; conflicting duplicates are gaps."""
    hours, conflicts = {}, set()
    for raw in sources._read_dwd_rows(raw_text):
        if raw.get('STATIONS_ID', '').lstrip('0') != station.station_id.lstrip('0'):
            continue
        stamp = sources._parse_dwd_timestamp(raw.get('MESS_DATUM'))
        if stamp is None or stamp > now + timedelta(minutes=5) or stamp < now - timedelta(hours=84):
            continue
        try:
            value = finite_number(raw.get('TT_TU'))
            if value == -999:
                value = None
        except (ValueError, TypeError):
            value = None
        if stamp in hours and hours[stamp][0] != value:
            conflicts.add(stamp)
        hours[stamp] = (value, raw)
    if not hours:
        raise ValueError('temperature_unavailable')
    latest = max(hours)
    rows = []
    for stamp, (value, raw) in sorted(hours.items()):
        if value is None or stamp in conflicts or stamp < latest - timedelta(hours=47):
            continue
        rows.append(dict(region_id=region_id, station_id=station.station_id, station_name=station.name,
            latitude=station.latitude, longitude=station.longitude, observed_at=stamp, received_at=now,
            value=value, source_url=sources.DWD_TEMPERATURE_PRODUCT_URL.format(station_id=station.station_id),
            _evidence={'quality': 'provisional', 'flags': {'QN_9': raw.get('QN_9')},
                       'original': {'row': raw, 'timezone': 'UTC', 'unit': '°C', 'heightM': 2}, 'basis': 'source_record'}))
    if not rows:
        raise ValueError('temperature_unavailable')
    return rows
